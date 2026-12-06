from rest_framework.permissions import BasePermission, SAFE_METHODS

ROLE_PERMISSION_MATRIX = {
    "OWNER": {
        "products.read",
        "products.write",
        "inventory.read",
        "inventory.adjust",
        "invoices.read",
        "invoices.create",
        "invoices.cancel",
        "invoices.return",
        "customers.read",
        "customers.write",
        "customers.export",
        "reports.sales",
        "reports.inventory",
        "reports.profit",
        "reports.export",
        "settings.read",
        "settings.write",
        "staff.read",
        "staff.manage",
        "support.manage",
    },
    "MANAGER": {
        "products.read",
        "products.write",
        "inventory.read",
        "inventory.adjust",
        "invoices.read",
        "invoices.create",
        "invoices.cancel",
        "invoices.return",
        "customers.read",
        "customers.write",
        "customers.export",
        "reports.sales",
        "reports.inventory",
        "reports.profit",
        "reports.export",
        "settings.read",
        "staff.read",
        "support.manage",
    },
    "CASHIER": {
        "products.read",
        "inventory.read",
        "invoices.read",
        "invoices.create",
        "customers.read",
        "customers.write",
        "reports.sales",
        "settings.read",
    },
}


def role_has_permission(role: str, permission_code: str) -> bool:
    return permission_code in ROLE_PERMISSION_MATRIX.get((role or "").upper(), set())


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


class StorePermissionMixin(IsStoreMember):
    """Checks granular read/write role permissions against ROLE_PERMISSION_MATRIX."""

    read_permission = None
    write_permission = None

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        perm = self.read_permission if request.method in SAFE_METHODS else self.write_permission
        if not perm:
            return True
        return role_has_permission(request.tenant_role, perm)


class CanManageProducts(StorePermissionMixin):
    message = "You do not have permission to modify products or categories."
    read_permission = "products.read"
    write_permission = "products.write"


class CanAdjustInventory(StorePermissionMixin):
    message = "Only Store Owners and Managers can adjust inventory."
    read_permission = "inventory.read"
    write_permission = "inventory.adjust"


class CanCreateInvoice(StorePermissionMixin):
    message = "You do not have permission to access or create invoices."
    read_permission = "invoices.read"
    write_permission = "invoices.create"


class CanCancelOrReturnInvoice(IsStoreMember):
    message = "Only Store Owners and Managers can cancel invoices or process returns."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and role_has_permission(
            request.tenant_role, "invoices.return"
        )


class CanManageCustomers(StorePermissionMixin):
    message = "You do not have permission to access customers."
    read_permission = "customers.read"
    write_permission = "customers.write"


class CanExportCustomers(IsStoreMember):
    message = "Only Store Owners and Managers can export customer data."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and role_has_permission(
            request.tenant_role, "customers.export"
        )


class CanViewProfitReports(IsStoreMember):
    message = "Profit reports are restricted to Store Owners and Managers."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and role_has_permission(
            request.tenant_role, "reports.profit"
        )


class CanExportReports(IsStoreMember):
    message = "Report exports are restricted to Store Owners and Managers."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and role_has_permission(
            request.tenant_role, "reports.export"
        )


class CanManageShopSettings(StorePermissionMixin):
    message = "Only Store Owners can modify shop and GST settings."
    read_permission = "settings.read"
    write_permission = "settings.write"


class CanManageStaff(StorePermissionMixin):
    message = "Only Store Owners can invite, update, or deactivate staff."
    read_permission = "staff.read"
    write_permission = "staff.manage"
