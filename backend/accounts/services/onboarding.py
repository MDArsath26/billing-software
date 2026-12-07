import logging
import re
from datetime import datetime, timedelta
from typing import Optional

from django.conf import settings
from django.db import transaction

from accounts.models import StoreMembership, StoreProfile, UserIdentity
from accounts.services.identity import build_auth_session_payload, get_or_create_user_identity
from accounts.services.notifications import notify_store_owner
from config.audit_logger import record_platform_audit
from config.idempotency import (
    compute_request_hash,
    lookup_idempotent_response,
    save_idempotent_response,
)
from tenants.models import SLUG_REGEX, Store, SubscriptionPlan
from tenants.services.entitlement_service import EntitlementService

logger = logging.getLogger(__name__)

GSTIN_REGEX = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")


class OnboardingError(Exception):
    def __init__(self, payload: dict, status_code: int = 400):
        self.payload = payload
        self.status_code = status_code
        super().__init__(str(payload))


def slugify_shop_name(raw_name: str) -> str:
    cleaned = (raw_name or "").strip().lower()
    cleaned = re.sub(r"[^a-z0-9\s-]", "", cleaned)
    cleaned = re.sub(r"\s+", "-", cleaned)
    cleaned = re.sub(r"-+", "-", cleaned).strip("-")
    return cleaned or "my-shop"


def generate_available_slug(base_name: str) -> str:
    base = slugify_shop_name(base_name)[:80]
    if not Store.objects(slug=base).first():
        return base
    for idx in range(2, 50):
        candidate = f"{base[:75]}-{idx}"
        if not Store.objects(slug=candidate).first():
            return candidate
    import secrets
    return f"{base[:70]}-{secrets.token_hex(3)}"


def _resolve_trial_and_free_plans() -> tuple[SubscriptionPlan, Optional[SubscriptionPlan]]:
    """Resolve the Premium trial plan (PRO preferred, fallback STARTER/FREE) and FREE fallback plan."""
    free_plan = SubscriptionPlan.objects(code="FREE", is_archived=False).first()
    trial_plan = (
        SubscriptionPlan.objects(code="PRO", is_archived=False).first()
        or SubscriptionPlan.objects(code="STARTER", is_archived=False).first()
        or free_plan
    )
    if not trial_plan:
        # Auto-bootstrap baseline plans in empty/fresh test environments so autopilot onboarding never fails
        free_plan = SubscriptionPlan(
            name="Free",
            code="FREE",
            description="Always-available free retail billing core.",
            price=0,
            billing_interval="MONTHLY",
        )
        free_plan.save()
        trial_plan = SubscriptionPlan(
            name="Pro",
            code="PRO",
            description="14-day Premium trial & growing retail plan.",
            price=499,
            billing_interval="MONTHLY",
            features={
                "custom_logo": True,
                "clothing_variants": True,
                "thermal_printing": True,
                "advanced_reports": True,
                "export_excel": True,
                "multi_user": True,
                "barcode_scanner_mode": True,
            },
            limits={"product_limit": 2000, "staff_limit": 10, "monthly_invoices": 5000},
        )
        trial_plan.save()
    return trial_plan, free_plan


def provision_self_service_shop(
    *,
    user,
    data: dict,
    idempotency_key: Optional[str] = None,
    request=None,
) -> tuple[dict, int]:
    """Provision Store, OWNER StoreMembership, StoreProfile, and idempotent 14-day Premium trial."""
    if not user or not user.is_authenticated:
        raise OnboardingError({"detail": "Authentication required."}, status_code=401)
    if user.is_staff or user.is_superuser:
        raise OnboardingError(
            {"detail": "Platform administrators cannot self-register retail stores."},
            status_code=403,
        )

    req_hash = compute_request_hash(data)
    if idempotency_key:
        cached_body, cached_status, conflict = lookup_idempotent_response(
            scope="onboarding_shop",
            owner_key=f"user:{user.id}",
            idempotency_key=idempotency_key,
            request_hash=req_hash,
        )
        if conflict:
            raise OnboardingError(cached_body, status_code=cached_status)
        if cached_body is not None:
            return cached_body, cached_status

    name = (data.get("name") or data.get("shop_name") or "").strip()
    owner_name = (data.get("owner_name") or "").strip()
    raw_slug = (data.get("slug") or "").strip().lower()
    city = (data.get("city") or "").strip()
    business_type = (data.get("business_type") or "").strip()[:64]
    address_line1 = (data.get("address_line1") or data.get("address") or "").strip()
    state = (data.get("state") or "").strip()
    state_code = (data.get("state_code") or "").strip()
    pincode = (data.get("pincode") or "").strip()
    phone = (data.get("phone") or "").strip()
    email = (data.get("email") or "").strip().lower()
    gst_enabled = bool(data.get("gst_enabled", False))
    gstin = (data.get("gstin") or "").strip().upper()
    tax_inclusive = bool(data.get("tax_inclusive", False))

    errors = {}
    if not name:
        errors["name"] = ["Shop name is required."]
    if raw_slug:
        if not SLUG_REGEX.match(raw_slug):
            errors["slug"] = ["Slug must contain only lowercase letters, numbers, and hyphens."]
        elif Store.objects(slug=raw_slug).first():
            errors["slug"] = ["This shop URL slug is already taken."]
    if gst_enabled:
        if not gstin:
            errors["gstin"] = ["GSTIN is required when GST is enabled."]
        elif not GSTIN_REGEX.match(gstin):
            errors["gstin"] = ["Enter a valid 15-character GSTIN (e.g. 29ABCDE1234F1Z5)."]

    if errors:
        raise OnboardingError(errors, status_code=400)

    slug = raw_slug or generate_available_slug(name)

    with transaction.atomic():
        identity = UserIdentity.objects.select_for_update().filter(user=user).first()
        if identity is None:
            identity = get_or_create_user_identity(user)

        if not (
            identity.email_verified
            or identity.phone_verified
            or identity.google_sub
            or getattr(identity, "allow_unverified_email_login", False)
        ):
            raise OnboardingError(
                {
                    "detail": "Verify your email, phone, or Google account before setting up a shop.",
                    "code": "VERIFICATION_REQUIRED",
                },
                status_code=403,
            )

        all_memberships = list(StoreMembership.objects(user_id=str(user.id)))
        existing_memberships = [m for m in all_memberships if getattr(m, "is_active", True)]
        if existing_memberships:
            existing_store = Store.objects(id=existing_memberships[0].store_id, is_deleted=False).first()
            if existing_store:
                session = build_auth_session_payload(user, identity=identity, requested_store_id=str(existing_store.id))
                payload = {
                    "already_provisioned": True,
                    "shop": {
                        "id": str(existing_store.id),
                        "name": existing_store.name,
                        "slug": existing_store.slug,
                        "status": existing_store.status,
                        "plan_expires_at": existing_store.plan_expires_at.isoformat() if existing_store.plan_expires_at else None,
                    },
                    **session,
                }
                if idempotency_key:
                    save_idempotent_response(
                        scope="onboarding_shop",
                        owner_key=f"user:{user.id}",
                        idempotency_key=idempotency_key,
                        status_code=200,
                        response_body=payload,
                        request_hash=req_hash,
                    )
                return payload, 200
        if all_memberships or identity.initial_trial_consumed:
            raise OnboardingError(
                {
                    "detail": "This account is limited to one shop during initial registration.",
                    "code": "ONE_SHOP_LIMIT_REACHED",
                },
                status_code=403,
            )

        if owner_name and not (user.first_name or user.last_name):
            parts = owner_name.split(" ", 1)
            user.first_name = parts[0][:150]
            user.last_name = parts[1][:150] if len(parts) > 1 else ""
            user.save(update_fields=["first_name", "last_name"])

        trial_plan, free_plan = _resolve_trial_and_free_plans()
        trial_days = int(getattr(settings, "TRIAL_DURATION_DAYS", 14) or 14)
        now = datetime.utcnow()

        grant_trial = not bool(identity.initial_trial_consumed)
        assigned_plan = trial_plan if grant_trial else (free_plan or trial_plan)
        assigned_status = "TRIAL" if grant_trial else "ACTIVE"
        plan_expires_at = (now + timedelta(days=trial_days)) if grant_trial else None

        store = None
        membership = None
        profile = None
        try:
            store = Store(
                name=name,
                slug=slug,
                status=assigned_status,
                subscription_plan_id=str(assigned_plan.id),
                plan_starts_at=now,
                plan_expires_at=plan_expires_at,
                plan_overrides={"features": {}, "limits": {}},
                currency="INR",
                time_zone="Asia/Kolkata",
            )
            store.save()

            membership = StoreMembership(
                user_id=str(user.id),
                store_id=str(store.id),
                role="OWNER",
                is_active=True,
            )
            membership.save()

            profile = StoreProfile(
                store_id=str(store.id),
                legal_name=name,
                trade_name=name,
                business_type=business_type,
                gst_enabled=gst_enabled,
                gstin=gstin if gst_enabled else "",
                tax_inclusive=tax_inclusive,
                phone=phone or identity.phone or "",
                email=email or identity.email or user.email or "",
                address_line1=address_line1,
                city=city,
                state=state,
                state_code=state_code or (gstin[:2] if gst_enabled and len(gstin) >= 2 else ""),
                pincode=pincode,
            )
            profile.save()

            if grant_trial:
                identity.initial_trial_consumed = True
                identity.save(update_fields=["initial_trial_consumed", "updated_at"])
        except Exception as exc:
            # Compensating cleanup across MongoDB if anything failed midway
            if profile and getattr(profile, "id", None):
                profile.delete()
            if membership and getattr(membership, "id", None):
                membership.delete()
            if store and getattr(store, "id", None):
                store.delete()
            logger.exception("Self-service shop provisioning failed and was rolled back.")
            raise OnboardingError(
                {"detail": f"Failed to provision shop: {exc}", "code": "PROVISIONING_FAILED"},
                status_code=400,
            ) from exc

    session = build_auth_session_payload(user, identity=identity, requested_store_id=str(store.id))
    response_payload = {
        "already_provisioned": False,
        "trial_activated": grant_trial,
        "trial_days": trial_days if grant_trial else 0,
        "shop": {
            "id": str(store.id),
            "name": store.name,
            "slug": store.slug,
            "status": store.status,
            "plan_name": assigned_plan.name,
            "plan_code": assigned_plan.code,
            "plan_starts_at": store.plan_starts_at.isoformat() if store.plan_starts_at else None,
            "plan_expires_at": store.plan_expires_at.isoformat() if store.plan_expires_at else None,
        },
        **session,
    }

    if idempotency_key:
        save_idempotent_response(
            scope="onboarding_shop",
            owner_key=f"user:{user.id}",
            idempotency_key=idempotency_key,
            status_code=201,
            response_body=response_payload,
            request_hash=req_hash,
        )

    record_platform_audit(
        action="SELF_SERVICE_SHOP_PROVISIONED",
        entity_type="Store",
        entity_id=str(store.id),
        store_id=str(store.id),
        after={
            "name": store.name,
            "slug": store.slug,
            "status": store.status,
            "plan_code": assigned_plan.code,
            "trial_activated": grant_trial,
        },
        actor=user,
        request=request,
    )

    notify_store_owner(
        store_id=str(store.id),
        category="TRIAL",
        severity="SUCCESS",
        title="Welcome to Kanakku! Your 14-day Premium trial is active",
        message=(
            f"Your shop '{store.name}' is ready. Explore POS billing, clothing variants, "
            "stock tracking, and reports. No card is required—your account safely returns "
            "to the Free plan when the trial ends."
        ),
        email=profile.email or None,
        metadata={"trial_days": trial_days if grant_trial else 0},
    )

    return response_payload, 201


def process_trial_expiries(*, dry_run: bool = False) -> dict:
    """Autopilot lifecycle task: warn expiring trials and downgrade expired trials to FREE without charging."""
    now = datetime.utcnow()
    warn_cutoff = now + timedelta(days=3)
    free_plan = SubscriptionPlan.objects(code="FREE", is_archived=False).first()

    warned = 0
    expired_count = 0

    trial_stores = Store.objects(status="TRIAL", is_deleted=False)
    for store in trial_stores:
        if not store.plan_expires_at:
            continue
        profile = StoreProfile.objects(store_id=str(store.id)).first()
        owner_email = profile.email if profile else None

        if store.plan_expires_at <= now:
            expired_count += 1
            if not dry_run:
                before = {"status": store.status, "subscription_plan_id": store.subscription_plan_id}
                store.status = "EXPIRED"
                store.status_reason = "14-day Premium trial ended; returned to Free experience."
                if free_plan:
                    store.subscription_plan_id = str(free_plan.id)
                store.save()
                EntitlementService.invalidate_store_cache(str(store.id))
                record_platform_audit(
                    action="TRIAL_EXPIRED_AUTO_DOWNGRADE",
                    entity_type="Store",
                    entity_id=str(store.id),
                    store_id=str(store.id),
                    before=before,
                    after={"status": "EXPIRED", "plan_code": "FREE"},
                )
                notify_store_owner(
                    store_id=str(store.id),
                    category="TRIAL",
                    severity="INFO",
                    title="Your 14-day Premium trial has ended",
                    message=(
                        "Your shop has automatically transitioned to the Free experience with zero charges. "
                        "All your products, customers, and invoices remain safely preserved."
                    ),
                    email=owner_email,
                )
        elif store.plan_expires_at <= warn_cutoff:
            warned += 1
            if not dry_run:
                days_left = max(1, (store.plan_expires_at - now).days + 1)
                notify_store_owner(
                    store_id=str(store.id),
                    category="TRIAL",
                    severity="WARNING",
                    title=f"Your 14-day Premium trial ends in {days_left} day(s)",
                    message=(
                        "No card is required and no automatic charges will occur. "
                        "At trial end, your shop continues smoothly on the Free plan with all data retained."
                    ),
                    email=owner_email,
                    metadata={"days_remaining": days_left},
                )

    return {"warned": warned, "expired": expired_count, "dry_run": dry_run}
