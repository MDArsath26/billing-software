import hmac
import logging
import secrets
from datetime import timedelta
from typing import Optional

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from accounts.models import AccountRecoveryRequest, StoreMembership, StoreProfile, UserIdentity
from accounts.services.bot_protection import BotProtectionError, verify_captcha_token
from accounts.services.challenges import (
    DEFAULT_MAX_ATTEMPTS,
    EMAIL_RESET_TTL_MINUTES,
    RESET_PASSWORD_IP_LIMIT,
    RateLimitBackendUnavailableError,
    RateLimitExceededError,
    enforce_rate_limit,
    get_request_ip,
    hash_challenge_secret,
)
from accounts.services.notifications import mask_contact_target
from accounts.validators import normalize_email, normalize_phone
from config.audit_logger import record_platform_audit
from tenants.models import Store

User = get_user_model()
logger = logging.getLogger(__name__)

RECOVERY_REQUEST_IP_LIMIT = 5
RECOVERY_REQUEST_TARGET_LIMIT = 3
ALLOWED_EVIDENCE_KEYS = (
    "phone_callback_verified",
    "shop_details_verified",
    "owner_name_matched",
    "recent_activity_confirmed",
)


class RecoveryServiceError(Exception):
    def __init__(self, payload: dict, status_code: int = 400):
        self.payload = payload
        self.status_code = status_code
        super().__init__(str(payload))


def _resolve_non_privileged_account(norm_identifier: str):
    """Look up an active non-privileged User matching normalized email or exact username."""
    if "@" in norm_identifier:
        identity = (
            UserIdentity.objects.select_related("user")
            .filter(email=norm_identifier)
            .first()
        )
        if identity and identity.user:
            user = identity.user
        else:
            matches = list(User.objects.filter(email__iexact=norm_identifier)[:2])
            user = matches[0] if len(matches) == 1 else None
    else:
        user = User.objects.filter(username=norm_identifier).first()

    if not user or not user.is_active or user.is_staff or user.is_superuser:
        return None, None
    identity = UserIdentity.objects.filter(user=user).first()
    return user, identity


def _sanitize_evidence_checklist(raw) -> dict:
    if not isinstance(raw, dict):
        return {}
    return {key: bool(raw[key]) for key in ALLOWED_EVIDENCE_KEYS if key in raw}


def _safe_owner_shops_summary(user_id: int) -> list[dict]:
    try:
        memberships = list(StoreMembership.objects(user_id=str(user_id), is_active=True))
    except Exception:
        return []
    shops = []
    for m in memberships:
        try:
            store = Store.objects(id=m.store_id, is_deleted=False).first()
            if not store:
                continue
            profile = StoreProfile.objects(store_id=str(store.id)).first()
            shops.append(
                {
                    "store_id": str(store.id),
                    "name": store.name,
                    "slug": store.slug,
                    "status": store.status,
                    "role": m.role,
                    "city": profile.city if profile else "",
                    "gst_enabled": bool(profile.gst_enabled) if profile else False,
                    "created_at": store.created_at.isoformat() if store.created_at else None,
                }
            )
        except Exception:
            continue
    return shops


def serialize_recovery_request(rec: AccountRecoveryRequest, *, include_shop_details: bool = False) -> dict:
    user = rec.user
    identity = UserIdentity.objects.filter(user=user).first() if user else None
    now = timezone.now()
    effective_status = rec.status
    if (
        rec.status == "APPROVED"
        and rec.token_consumed_at is None
        and rec.token_expires_at
        and rec.token_expires_at <= now
    ):
        effective_status = "EXPIRED"

    data = {
        "id": rec.id,
        "reference_code": rec.reference_code,
        "submitted_identifier": rec.submitted_identifier,
        "claimed_full_name": rec.claimed_full_name,
        "claimed_shop_name": rec.claimed_shop_name,
        "contact_email": rec.contact_email,
        "contact_phone": rec.contact_phone,
        "reason": rec.reason,
        "status": effective_status,
        "evidence_checklist": rec.evidence_checklist or {},
        "verification_notes": rec.verification_notes or "",
        "rejection_reason": rec.rejection_reason or "",
        "reviewed_by": rec.reviewed_by or "",
        "reviewed_at": rec.reviewed_at.isoformat() if rec.reviewed_at else None,
        "approved_by": rec.approved_by or "",
        "approved_at": rec.approved_at.isoformat() if rec.approved_at else None,
        "token_expires_at": rec.token_expires_at.isoformat() if rec.token_expires_at else None,
        "token_consumed_at": rec.token_consumed_at.isoformat() if rec.token_consumed_at else None,
        "attempts": rec.attempts,
        "max_attempts": rec.max_attempts,
        "account": {
            "username": user.username if user else "",
            "email": (identity.email if identity else None) or (user.email if user else ""),
            "email_verified": bool(identity.email_verified) if identity else False,
            "phone": identity.phone if identity else "",
            "phone_verified": bool(identity.phone_verified) if identity else False,
            "registration_policy": getattr(identity, "registration_policy", "LEGACY") if identity else "LEGACY",
        },
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }
    if include_shop_details and user:
        data["shops"] = _safe_owner_shops_summary(user.id)
    return data


def submit_public_recovery_request(
    *,
    identifier: Optional[str] = None,
    claimed_full_name: str = "",
    claimed_shop_name: str = "",
    contact_email: Optional[str] = None,
    contact_phone: Optional[str] = None,
    reason: str = "",
    captcha_token: Optional[str] = None,
    request=None,
) -> dict:
    """Rate-limited, anti-enumerating public submission for manual support-assisted recovery."""
    ip_addr = get_request_ip(request)
    try:
        enforce_rate_limit("recovery_req_ip", ip_addr, RECOVERY_REQUEST_IP_LIMIT)
        verify_captcha_token(captcha_token, remote_ip=ip_addr)
    except RateLimitExceededError as exc:
        raise RecoveryServiceError(
            {"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status_code=429
        ) from exc
    except RateLimitBackendUnavailableError as exc:
        raise RecoveryServiceError(
            {"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503
        ) from exc
    except BotProtectionError as exc:
        raise RecoveryServiceError(exc.payload, status_code=exc.status_code) from exc

    raw_identifier = (identifier or "").strip()
    norm_identifier = normalize_email(raw_identifier) if "@" in raw_identifier else raw_identifier
    clean_name = " ".join((claimed_full_name or "").strip().split())[:150]
    clean_shop = " ".join((claimed_shop_name or "").strip().split())[:150]
    clean_reason = (reason or "").strip()[:500]

    errors = {}
    if not norm_identifier or len(norm_identifier) > 254:
        errors["identifier"] = ["Enter the registered email address or username for your account."]
    elif "@" in norm_identifier:
        try:
            validate_email(norm_identifier)
        except DjangoValidationError:
            errors["identifier"] = ["Enter a valid email address or username."]

    norm_contact_email = ""
    if isinstance(contact_email, str) and contact_email.strip():
        cand_email = normalize_email(contact_email) or ""
        try:
            validate_email(cand_email)
            norm_contact_email = cand_email
        except DjangoValidationError:
            errors["contact_email"] = ["Enter a valid contact email address."]

    norm_contact_phone = ""
    if isinstance(contact_phone, str) and contact_phone.strip():
        try:
            norm_contact_phone = normalize_phone(contact_phone) or ""
        except ValueError as exc:
            errors["contact_phone"] = [str(exc)]

    if not norm_contact_phone and not norm_contact_email:
        errors["contact_phone"] = [
            "Provide a reachable phone number or callback email so support can verify your identity."
        ]
    if not clean_name:
        errors["claimed_full_name"] = ["Owner full name is required for ownership verification."]

    if errors:
        raise RecoveryServiceError({**errors, "code": "VALIDATION_ERROR"}, status_code=400)

    try:
        enforce_rate_limit(
            "recovery_req_target", norm_identifier.lower(), RECOVERY_REQUEST_TARGET_LIMIT
        )
    except RateLimitExceededError as exc:
        raise RecoveryServiceError(
            {"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status_code=429
        ) from exc
    except RateLimitBackendUnavailableError as exc:
        raise RecoveryServiceError(
            {"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503
        ) from exc

    uniform_response = {
        "accepted": True,
        "detail": (
            "If a matching shop account exists, your support-assisted recovery request has been logged. "
            "Our support team will verify ownership out of band before issuing a one-time recovery token."
        ),
    }

    user, _identity = _resolve_non_privileged_account(norm_identifier)
    if user is None:
        return uniform_response

    existing_open = AccountRecoveryRequest.objects.filter(
        user=user,
        status__in=("PENDING", "UNDER_REVIEW", "APPROVED"),
    ).filter(
        Q(status__in=("PENDING", "UNDER_REVIEW")) | Q(token_expires_at__gt=timezone.now())
    ).first()
    if existing_open is not None:
        return uniform_response

    ref_code = f"REC-{secrets.token_hex(4).upper()}"
    rec = AccountRecoveryRequest.objects.create(
        reference_code=ref_code,
        user=user,
        submitted_identifier=norm_identifier,
        claimed_full_name=clean_name,
        claimed_shop_name=clean_shop,
        contact_email=norm_contact_email,
        contact_phone=norm_contact_phone,
        reason=clean_reason,
        status="PENDING",
        request_ip="" if ip_addr == "unknown" else ip_addr[:64],
    )

    masked_id = mask_contact_target("EMAIL" if "@" in norm_identifier else "OTHER", norm_identifier)
    record_platform_audit(
        action="RECOVERY_REQUEST_SUBMITTED",
        entity_type="AccountRecoveryRequest",
        entity_id=str(rec.id),
        after={
            "reference_code": rec.reference_code,
            "identifier_masked": masked_id,
            "status": rec.status,
        },
        actor=user,
        request=request,
    )
    return uniform_response


def list_admin_recovery_requests(
    *,
    status_filter: str = "ALL",
    search: str = "",
    page: int = 1,
    page_size: int = 20,
) -> dict:
    qs = AccountRecoveryRequest.objects.select_related("user").order_by("-created_at")
    norm_status = (status_filter or "").strip().upper()
    if norm_status and norm_status != "ALL":
        qs = qs.filter(status=norm_status)

    cleaned_search = (search or "").strip()
    if cleaned_search:
        qs = qs.filter(
            Q(reference_code__icontains=cleaned_search)
            | Q(submitted_identifier__icontains=cleaned_search)
            | Q(claimed_full_name__icontains=cleaned_search)
            | Q(claimed_shop_name__icontains=cleaned_search)
            | Q(contact_phone__icontains=cleaned_search)
            | Q(contact_email__icontains=cleaned_search)
        )

    total = qs.count()
    page = max(1, int(page))
    page_size = min(max(1, int(page_size)), 100)
    offset = (page - 1) * page_size
    items = [serialize_recovery_request(rec) for rec in qs[offset : offset + page_size]]
    return {
        "results": items,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": max((total + page_size - 1) // page_size, 1),
        },
    }


def get_admin_recovery_request_detail(request_id: int) -> dict:
    rec = AccountRecoveryRequest.objects.select_related("user").filter(pk=request_id).first()
    if not rec:
        raise RecoveryServiceError({"detail": "Recovery request not found."}, status_code=404)
    return serialize_recovery_request(rec, include_shop_details=True)


def review_recovery_request(
    *,
    request_id: int,
    admin_user,
    verification_notes: str = "",
    evidence_checklist: Optional[dict] = None,
    request=None,
) -> dict:
    notes = (verification_notes or "").strip()
    checklist = _sanitize_evidence_checklist(evidence_checklist)
    if not notes and not checklist:
        raise RecoveryServiceError(
            {"verification_notes": ["Record verification notes or evidence checks."]},
            status_code=400,
        )

    now = timezone.now()
    admin_label = getattr(admin_user, "email", "") or getattr(admin_user, "username", "")
    with transaction.atomic():
        rec = (
            AccountRecoveryRequest.objects.select_for_update()
            .select_related("user")
            .filter(pk=request_id)
            .first()
        )
        if not rec:
            raise RecoveryServiceError({"detail": "Recovery request not found."}, status_code=404)
        if rec.status not in ("PENDING", "UNDER_REVIEW"):
            raise RecoveryServiceError(
                {"detail": f"Cannot review a recovery request in status {rec.status}."},
                status_code=400,
            )

        before = {"status": rec.status, "verification_notes": rec.verification_notes}
        rec.status = "UNDER_REVIEW"
        if notes:
            rec.verification_notes = notes
        if checklist:
            merged = dict(rec.evidence_checklist or {})
            merged.update(checklist)
            rec.evidence_checklist = merged
        rec.reviewed_by = admin_label
        rec.reviewed_at = now
        rec.save(
            update_fields=[
                "status",
                "verification_notes",
                "evidence_checklist",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            ]
        )

    record_platform_audit(
        action="RECOVERY_REQUEST_REVIEWED",
        entity_type="AccountRecoveryRequest",
        entity_id=str(rec.id),
        before=before,
        after={
            "status": rec.status,
            "evidence_checklist": rec.evidence_checklist,
        },
        reason=notes[:500],
        actor=admin_user,
        request=request,
    )
    return serialize_recovery_request(rec, include_shop_details=True)


def approve_recovery_request(
    *,
    request_id: int,
    admin_user,
    verification_notes: str = "",
    evidence_checklist: Optional[dict] = None,
    ttl_minutes: int = EMAIL_RESET_TTL_MINUTES,
    request=None,
) -> dict:
    notes = (verification_notes or "").strip()
    checklist = _sanitize_evidence_checklist(evidence_checklist)
    now = timezone.now()
    admin_label = getattr(admin_user, "email", "") or getattr(admin_user, "username", "")
    raw_token = secrets.token_urlsafe(32)
    expires_at = now + timedelta(minutes=max(5, int(ttl_minutes or EMAIL_RESET_TTL_MINUTES)))

    with transaction.atomic():
        rec = (
            AccountRecoveryRequest.objects.select_for_update()
            .select_related("user")
            .filter(pk=request_id)
            .first()
        )
        if not rec:
            raise RecoveryServiceError({"detail": "Recovery request not found."}, status_code=404)
        if rec.status not in ("PENDING", "UNDER_REVIEW"):
            raise RecoveryServiceError(
                {"detail": f"Cannot approve a recovery request in status {rec.status}."},
                status_code=400,
            )
        user = rec.user
        if not user or not user.is_active or user.is_staff or user.is_superuser:
            raise RecoveryServiceError(
                {"detail": "Target account is not eligible for self-service recovery approval."},
                status_code=403,
            )

        effective_notes = notes or (rec.verification_notes or "").strip()
        if not effective_notes:
            raise RecoveryServiceError(
                {
                    "verification_notes": [
                        "Verification evidence summary is required before approving recovery."
                    ]
                },
                status_code=400,
            )

        # Invalidate any previously approved unconsumed tokens for this user.
        AccountRecoveryRequest.objects.filter(
            user=user,
            status="APPROVED",
            token_consumed_at__isnull=True,
        ).exclude(pk=rec.pk).update(status="EXPIRED", token_consumed_at=now)

        merged_checklist = dict(rec.evidence_checklist or {})
        merged_checklist.update(checklist)
        before = {"status": rec.status}

        rec.status = "APPROVED"
        rec.verification_notes = effective_notes
        rec.evidence_checklist = merged_checklist
        if not rec.reviewed_at:
            rec.reviewed_by = admin_label
            rec.reviewed_at = now
        rec.approved_by = admin_label
        rec.approved_at = now
        rec.recovery_token_hash = hash_challenge_secret(raw_token)
        rec.token_expires_at = expires_at
        rec.token_consumed_at = None
        rec.attempts = 0
        rec.save()

    record_platform_audit(
        action="RECOVERY_REQUEST_APPROVED",
        entity_type="AccountRecoveryRequest",
        entity_id=str(rec.id),
        before=before,
        after={
            "status": "APPROVED",
            "evidence_checklist": rec.evidence_checklist,
            "token_expires_at": expires_at.isoformat(),
        },
        reason=effective_notes[:500],
        actor=admin_user,
        request=request,
    )
    record_platform_audit(
        action="RECOVERY_TOKEN_ISSUED",
        entity_type="AccountRecoveryRequest",
        entity_id=str(rec.id),
        after={
            "reference_code": rec.reference_code,
            "delivery_mode": "OUT_OF_BAND_SUPER_ADMIN",
            "expires_at": expires_at.isoformat(),
        },
        actor=admin_user,
        request=request,
    )

    data = serialize_recovery_request(rec, include_shop_details=True)
    # Never send raw token to unverified email; return once to Super Admin for out-of-band delivery.
    data["recovery_token"] = raw_token
    data["delivery_notice"] = (
        "Share this single-use token out of band over a verified support channel. "
        "It will not be emailed to unverified addresses and cannot be viewed again."
    )
    return data


def reject_recovery_request(
    *,
    request_id: int,
    admin_user,
    rejection_reason: str,
    request=None,
) -> dict:
    reason = (rejection_reason or "").strip()
    if not reason:
        raise RecoveryServiceError(
            {"rejection_reason": ["Rejection reason is required."]},
            status_code=400,
        )

    now = timezone.now()
    admin_label = getattr(admin_user, "email", "") or getattr(admin_user, "username", "")
    with transaction.atomic():
        rec = (
            AccountRecoveryRequest.objects.select_for_update()
            .select_related("user")
            .filter(pk=request_id)
            .first()
        )
        if not rec:
            raise RecoveryServiceError({"detail": "Recovery request not found."}, status_code=404)
        if rec.status in ("COMPLETED", "REJECTED", "EXPIRED"):
            raise RecoveryServiceError(
                {"detail": f"Cannot reject a recovery request in status {rec.status}."},
                status_code=400,
            )
        before = {"status": rec.status}
        rec.status = "REJECTED"
        rec.rejection_reason = reason[:500]
        rec.recovery_token_hash = ""
        rec.token_consumed_at = rec.token_consumed_at or now
        if not rec.reviewed_at:
            rec.reviewed_by = admin_label
            rec.reviewed_at = now
        rec.save()

    record_platform_audit(
        action="RECOVERY_REQUEST_REJECTED",
        entity_type="AccountRecoveryRequest",
        entity_id=str(rec.id),
        before=before,
        after={"status": "REJECTED"},
        reason=reason[:500],
        actor=admin_user,
        request=request,
    )
    return serialize_recovery_request(rec, include_shop_details=True)


def complete_support_assisted_recovery(
    *,
    identifier: Optional[str] = None,
    raw_token: Optional[str] = None,
    new_password: Optional[str] = None,
    confirm_password: Optional[str] = None,
    request=None,
) -> dict:
    """Validate and consume an approved support-assisted single-use recovery token."""
    ip_addr = get_request_ip(request)
    try:
        enforce_rate_limit("reset_ip", ip_addr, RESET_PASSWORD_IP_LIMIT)
    except RateLimitExceededError as exc:
        raise RecoveryServiceError({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status_code=429) from exc
    except RateLimitBackendUnavailableError as exc:
        raise RecoveryServiceError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503) from exc

    raw_id = (identifier or "").strip()
    norm_id = normalize_email(raw_id) if "@" in raw_id else raw_id
    cleaned_token = (raw_token or "").strip()
    cleaned_password = new_password if isinstance(new_password, str) else ""

    errors = {}
    if not norm_id:
        errors["identifier"] = ["Registered email or username is required."]
    if not cleaned_token:
        errors["token"] = ["Support recovery token is required."]
    if not cleaned_password:
        errors["new_password"] = ["New password is required."]
    if confirm_password is not None and cleaned_password != confirm_password:
        errors["confirm_password"] = ["Password confirmation does not match."]
    if errors:
        raise RecoveryServiceError({**errors, "code": "VALIDATION_ERROR"}, status_code=400)

    try:
        enforce_rate_limit("reset_support_target", norm_id.lower(), DEFAULT_MAX_ATTEMPTS * 2)
    except RateLimitExceededError as exc:
        raise RecoveryServiceError({"detail": str(exc), "code": "RATE_LIMIT_EXCEEDED"}, status_code=429) from exc
    except RateLimitBackendUnavailableError as exc:
        raise RecoveryServiceError({"detail": str(exc), "code": "CACHE_UNAVAILABLE"}, status_code=503) from exc

    user, _identity = _resolve_non_privileged_account(norm_id)
    now = timezone.now()
    rec = None
    if user is not None:
        rec = (
            AccountRecoveryRequest.objects.select_related("user")
            .filter(
                user=user,
                status="APPROVED",
                token_consumed_at__isnull=True,
            )
            .order_by("-approved_at", "-created_at")
            .first()
        )

    if not rec or not rec.recovery_token_hash or not rec.token_expires_at or rec.token_expires_at <= now:
        if rec and rec.token_expires_at and rec.token_expires_at <= now:
            AccountRecoveryRequest.objects.filter(pk=rec.pk, status="APPROVED").update(status="EXPIRED")
        raise RecoveryServiceError(
            {"detail": "Invalid or expired recovery token.", "code": "INVALID_OR_EXPIRED_TOKEN"},
            status_code=400,
        )

    if rec.attempts >= rec.max_attempts:
        AccountRecoveryRequest.objects.filter(pk=rec.pk, status="APPROVED").update(
            status="EXPIRED", token_consumed_at=now
        )
        raise RecoveryServiceError(
            {"detail": "Maximum verification attempts exceeded. Please submit a new recovery request.", "code": "MAX_ATTEMPTS_EXCEEDED"},
            status_code=429,
        )

    provided_hash = hash_challenge_secret(cleaned_token)
    if not hmac.compare_digest(rec.recovery_token_hash, provided_hash):
        AccountRecoveryRequest.objects.filter(pk=rec.pk).update(attempts=F("attempts") + 1)
        rec.refresh_from_db(fields=["attempts"])
        if rec.attempts >= rec.max_attempts:
            AccountRecoveryRequest.objects.filter(pk=rec.pk, status="APPROVED").update(
                status="EXPIRED", token_consumed_at=now
            )
            raise RecoveryServiceError(
                {"detail": "Maximum verification attempts exceeded. Please submit a new recovery request.", "code": "MAX_ATTEMPTS_EXCEEDED"},
                status_code=429,
            )
        raise RecoveryServiceError(
            {"detail": "Invalid or expired recovery token.", "code": "INVALID_OR_EXPIRED_TOKEN"},
            status_code=400,
        )

    with transaction.atomic():
        locked = (
            AccountRecoveryRequest.objects.select_for_update()
            .select_related("user")
            .filter(pk=rec.pk, status="APPROVED", token_consumed_at__isnull=True)
            .first()
        )
        if not locked or not locked.token_expires_at or locked.token_expires_at <= now:
            raise RecoveryServiceError(
                {"detail": "Invalid or expired recovery token.", "code": "INVALID_OR_EXPIRED_TOKEN"},
                status_code=400,
            )
        if locked.attempts >= locked.max_attempts:
            raise RecoveryServiceError(
                {"detail": "Maximum verification attempts exceeded.", "code": "MAX_ATTEMPTS_EXCEEDED"},
                status_code=429,
            )

        target_user = locked.user
        if not target_user or not target_user.is_active or target_user.is_staff or target_user.is_superuser:
            raise RecoveryServiceError(
                {"detail": "Invalid or expired recovery token.", "code": "INVALID_OR_EXPIRED_TOKEN"},
                status_code=400,
            )

        try:
            validate_password(cleaned_password, user=target_user)
        except DjangoValidationError as exc:
            raise RecoveryServiceError(
                {"new_password": list(exc.messages), "code": "VALIDATION_ERROR"},
                status_code=400,
            )

        locked.token_consumed_at = now
        locked.status = "COMPLETED"
        locked.recovery_token_hash = ""
        locked.save(update_fields=["token_consumed_at", "status", "recovery_token_hash", "updated_at"])
        target_user.set_password(cleaned_password)
        target_user.save(update_fields=["password"])

    record_platform_audit(
        action="RECOVERY_TOKEN_CONSUMED",
        entity_type="AccountRecoveryRequest",
        entity_id=str(locked.id),
        after={"reference_code": locked.reference_code, "status": "COMPLETED"},
        actor=target_user,
        request=request,
    )
    record_platform_audit(
        action="PASSWORD_RECOVERY_COMPLETED",
        entity_type="User",
        entity_id=str(target_user.id),
        after={"method": "SUPPORT_ASSISTED_RECOVERY", "reference_code": locked.reference_code},
        actor=target_user,
        request=request,
    )
    return {"detail": "Password has been reset successfully. You can now sign in."}
