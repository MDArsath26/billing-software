import logging

from bson import ObjectId
from bson.errors import InvalidId
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import STORE_ROLE_CHOICES, StoreMembership, UserIdentity
from accounts.permissions import CanManageStaff
from accounts.services.identity import create_user_with_unique_username
from accounts.services.notifications import notify_store_owner
from accounts.validators import normalize_email, normalize_phone
from config.audit_logger import record_platform_audit
from tenants.services.entitlement_service import EntitlementService

User = get_user_model()
logger = logging.getLogger(__name__)


def _serialize_staff_member(membership: StoreMembership) -> dict:
    user = None
    try:
        user = User.objects.filter(id=int(membership.user_id)).first()
    except (ValueError, TypeError):
        user = None
    identity = getattr(user, "identity", None) if user else None
    full_name = ""
    if user:
        full_name = f"{user.first_name} {user.last_name}".strip() or user.username
    return {
        "id": str(membership.id),
        "user_id": membership.user_id,
        "username": user.username if user else "",
        "full_name": full_name,
        "email": (identity.email if identity and identity.email else (user.email if user else "")) or "",
        "phone": (identity.phone if identity else "") or "",
        "role": membership.role,
        "is_active": bool(membership.is_active),
        "created_at": membership.created_at.isoformat() if membership.created_at else None,
    }


class StaffListCreateAPIView(APIView):
    """List store staff memberships and invite/add new staff members (OWNER only for writes)."""

    permission_classes = [CanManageStaff]

    def get(self, request):
        store_id = str(request.tenant.id)
        memberships = StoreMembership.objects(store_id=store_id).order_by("-created_at")
        return Response(
            [_serialize_staff_member(m) for m in memberships],
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        store_id = str(request.tenant.id)
        data = request.data if isinstance(request.data, dict) else {}

        full_name = (data.get("full_name") or data.get("name") or "").strip()
        raw_email = data.get("email")
        raw_phone = data.get("phone")
        password = data.get("password") or ""
        role = (data.get("role") or "CASHIER").strip().upper()

        errors = {}
        if role not in STORE_ROLE_CHOICES:
            errors["role"] = [f"Role must be one of {STORE_ROLE_CHOICES}."]

        norm_email = normalize_email(raw_email) if raw_email else None
        if norm_email:
            try:
                validate_email(norm_email)
            except DjangoValidationError:
                errors["email"] = ["Enter a valid email address."]

        norm_phone = None
        if raw_phone:
            try:
                norm_phone = normalize_phone(raw_phone)
            except ValueError as exc:
                errors["phone"] = [str(exc)]

        if not norm_email and not norm_phone:
            errors["email"] = ["Provide at least an email address or phone number for staff."]

        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        # Check optional configurable subscription limit if enforcement is enabled
        from django.conf import settings

        if getattr(settings, "ENFORCE_SUBSCRIPTION_LIMITS", False):
            within, used, max_limit = EntitlementService.check_limit(store_id, "staff_limit")
            if not within:
                return Response(
                    {
                        "detail": f"Staff limit reached ({used}/{max_limit}). Upgrade plan to add more staff.",
                        "code": "STAFF_LIMIT_REACHED",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

        user = None
        user_created = False
        with transaction.atomic():
            if norm_email:
                ident = UserIdentity.objects.select_for_update().select_related("user").filter(email=norm_email).first()
                if ident:
                    user = ident.user
                else:
                    user = User.objects.filter(email__iexact=norm_email).first()
            if user is None and norm_phone:
                ident = UserIdentity.objects.select_for_update().select_related("user").filter(phone=norm_phone).first()
                if ident:
                    user = ident.user

            if user is not None:
                if user.is_staff or user.is_superuser:
                    return Response(
                        {"detail": "Platform administrator accounts cannot be added as store staff."},
                        status=status.HTTP_403_FORBIDDEN,
                    )
                other_store_mem = StoreMembership.objects(
                    user_id=str(user.id),
                    store_id__ne=store_id,
                    is_active=True,
                ).first()
                if other_store_mem:
                    return Response(
                        {"detail": "This account already belongs to another active store."},
                        status=status.HTTP_409_CONFLICT,
                    )
                existing_mem = StoreMembership.objects(user_id=str(user.id), store_id=store_id).first()
                if existing_mem:
                    if existing_mem.is_active:
                        return Response(
                            {"detail": "This user is already an active member of your store."},
                            status=status.HTTP_409_CONFLICT,
                        )
                    existing_mem.is_active = True
                    existing_mem.role = role
                    existing_mem.save()
                    record_platform_audit(
                        action="STAFF_REACTIVATED",
                        entity_type="StoreMembership",
                        entity_id=str(existing_mem.id),
                        store_id=store_id,
                        after={"role": role, "is_active": True},
                        request=request,
                    )
                    return Response(_serialize_staff_member(existing_mem), status=status.HTTP_201_CREATED)
            else:
                if not password or len(str(password)) < 8:
                    return Response(
                        {"password": ["A password of at least 8 characters is required for new staff accounts."]},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                try:
                    validate_password(password)
                except DjangoValidationError as exc:
                    return Response({"password": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

                parts = " ".join(full_name.split()).split(" ", 1) if full_name else []
                first_name = parts[0][:150] if parts else ""
                last_name = parts[1][:150] if len(parts) > 1 else ""
                user = create_user_with_unique_username(
                    email=norm_email or "",
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                    usable_password=True,
                )
                UserIdentity.objects.create(
                    user=user,
                    email=norm_email,
                    email_verified=False,
                    phone=norm_phone,
                    phone_verified=False,
                    allow_unverified_email_login=bool(norm_email),
                    registration_policy="STAFF_INVITE",
                )
                user_created = True

        membership = StoreMembership(
            user_id=str(user.id),
            store_id=store_id,
            role=role,
            is_active=True,
        )
        membership.save()

        EntitlementService.invalidate_store_cache(store_id)
        record_platform_audit(
            action="STAFF_ADDED",
            entity_type="StoreMembership",
            entity_id=str(membership.id),
            store_id=store_id,
            after={
                "staff_user_id": str(user.id),
                "role": role,
                "user_created": user_created,
            },
            request=request,
        )
        notify_store_owner(
            store_id=store_id,
            category="SECURITY",
            severity="INFO",
            title=f"Staff member added ({role})",
            message=f"{full_name or norm_email or norm_phone} was granted {role} access.",
        )

        return Response(_serialize_staff_member(membership), status=status.HTTP_201_CREATED)


class StaffDetailAPIView(APIView):
    """Update a staff member's role or deactivate/reactivate their store access."""

    permission_classes = [CanManageStaff]

    def _get_membership(self, store_id: str, membership_id: str):
        try:
            oid = ObjectId(membership_id)
        except (InvalidId, TypeError):
            return None
        return StoreMembership.objects(id=oid, store_id=store_id).first()

    def put(self, request, membership_id):
        return self.patch(request, membership_id)

    def patch(self, request, membership_id):
        store_id = str(request.tenant.id)
        membership = self._get_membership(store_id, membership_id)
        if not membership:
            return Response({"detail": "Staff member not found."}, status=status.HTTP_404_NOT_FOUND)

        data = request.data if isinstance(request.data, dict) else {}
        before = {"role": membership.role, "is_active": bool(membership.is_active)}

        new_role = (data.get("role") or membership.role).strip().upper()
        if new_role not in STORE_ROLE_CHOICES:
            return Response(
                {"role": [f"Role must be one of {STORE_ROLE_CHOICES}."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_active = bool(data["is_active"]) if "is_active" in data else membership.is_active

        # Guard: never allow removing/demoting the last active OWNER
        if membership.role == "OWNER" and (new_role != "OWNER" or not new_active):
            other_owners = StoreMembership.objects(
                store_id=store_id,
                role="OWNER",
                is_active=True,
                id__ne=membership.id,
            ).count()
            if other_owners == 0:
                return Response(
                    {"detail": "At least one active Store Owner is required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        membership.role = new_role
        membership.is_active = new_active
        membership.save()

        EntitlementService.invalidate_store_cache(store_id)
        record_platform_audit(
            action="STAFF_UPDATED",
            entity_type="StoreMembership",
            entity_id=str(membership.id),
            store_id=store_id,
            before=before,
            after={"role": membership.role, "is_active": bool(membership.is_active)},
            request=request,
        )
        return Response(_serialize_staff_member(membership), status=status.HTTP_200_OK)

    def delete(self, request, membership_id):
        store_id = str(request.tenant.id)
        membership = self._get_membership(store_id, membership_id)
        if not membership:
            return Response({"detail": "Staff member not found."}, status=status.HTTP_404_NOT_FOUND)

        if membership.role == "OWNER":
            other_owners = StoreMembership.objects(
                store_id=store_id,
                role="OWNER",
                is_active=True,
                id__ne=membership.id,
            ).count()
            if other_owners == 0:
                return Response(
                    {"detail": "Cannot deactivate the only active Store Owner."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        before = {"role": membership.role, "is_active": bool(membership.is_active)}
        membership.is_active = False
        membership.save()
        EntitlementService.invalidate_store_cache(store_id)
        record_platform_audit(
            action="STAFF_DEACTIVATED",
            entity_type="StoreMembership",
            entity_id=str(membership.id),
            store_id=store_id,
            before=before,
            after={"role": membership.role, "is_active": False},
            request=request,
        )
        return Response({"detail": "Staff access deactivated."}, status=status.HTTP_200_OK)
