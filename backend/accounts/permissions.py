from rest_framework.permissions import BasePermission


class IsPlatformSuperAdmin(BasePermission):
    """Allows access only to authenticated platform administrators (Super Admins)."""

    message = "Access restricted to platform administrators."

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False

        if getattr(user, "is_superuser", False):
            return True

        if getattr(user, "is_platform_admin", False) or getattr(user, "role", None) == "SUPER_ADMIN":
            return True

        auth_token = getattr(request, "auth", None)
        if auth_token is not None:
            try:
                if bool(auth_token.get("is_platform_admin", False)):
                    return True
                if auth_token.get("role") == "SUPER_ADMIN":
                    return True
            except Exception:
                pass

        return False


IsSuperAdmin = IsPlatformSuperAdmin


class IsStoreMember(BasePermission):
    """Requires an authenticated user bound to an active tenant store."""

    message = "Active store membership is required."

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False
        return bool(getattr(request, "tenant", None) and getattr(request, "tenant_role", None))


class IsStoreOwner(IsStoreMember):
    message = "Store Owner role is required."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.tenant_role == "OWNER"


class IsStoreManager(IsStoreMember):
    message = "Store Owner or Manager role is required."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.tenant_role in ("OWNER", "MANAGER")


class IsStoreCashier(IsStoreMember):
    message = "Store staff role is required."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.tenant_role in (
            "OWNER",
            "MANAGER",
            "CASHIER",
        )
