import {
  BarChart3,
  Boxes,
  HelpCircle,
  LayoutDashboard,
  Package,
  PlusCircle,
  Receipt,
  Settings,
  Shield,
  Users,
} from "lucide-react";

/**
 * Canonical shop-workspace route metadata shared between desktop Sidebar and mobile bottom nav.
 */
export function getOwnerNavItems(hasPermission) {
  return [
    { path: "/dashboard", label: "Dashboard", mobileLabel: "Home", group: "Operations", icon: LayoutDashboard, visible: true },
    {
      path: "/sales/new",
      label: "POS Billing",
      mobileLabel: "New Sale",
      group: "Operations",
      icon: PlusCircle,
      visible: hasPermission("invoices.create"),
      isPrimaryAction: true,
    },
    {
      path: "/sales",
      label: "Sales & Returns",
      mobileLabel: "Sales",
      group: "Operations",
      icon: Receipt,
      visible: hasPermission("invoices.read"),
    },
    {
      path: "/products",
      label: "Products & Variants",
      mobileLabel: "Products",
      group: "Catalogue & Stock",
      icon: Package,
      visible: hasPermission("products.read"),
    },
    {
      path: "/inventory",
      label: "Inventory & Ledger",
      mobileLabel: "Inventory",
      group: "Catalogue & Stock",
      icon: Boxes,
      visible: hasPermission("inventory.read"),
    },
    {
      path: "/customers",
      label: "Customers",
      mobileLabel: "Customers",
      group: "Insights & Team",
      icon: Users,
      visible: hasPermission("customers.read"),
    },
    {
      path: "/reports",
      label: "Reports & Exports",
      mobileLabel: "Reports",
      group: "Insights & Team",
      icon: BarChart3,
      visible: hasPermission("reports.sales"),
    },
    {
      path: "/staff",
      label: "Staff & Roles",
      mobileLabel: "Staff",
      group: "Insights & Team",
      icon: Shield,
      visible: hasPermission("staff.read"),
    },
    {
      path: "/settings",
      label: "Shop Settings",
      mobileLabel: "Settings",
      group: "Workspace",
      icon: Settings,
      visible: hasPermission("settings.read"),
    },
    {
      path: "/help",
      label: "Plan, Export & Help",
      mobileLabel: "Plan & Help",
      group: "Workspace",
      icon: HelpCircle,
      visible: true,
    },
  ].filter((item) => item.visible);
}

export function isOwnerNavPathActive(pathname, path) {
  if (path === "/sales") {
    return (
      pathname === "/sales" ||
      (pathname.startsWith("/sales/") && pathname !== "/sales/new")
    );
  }
  return (
    pathname === path ||
    (path !== "/dashboard" &&
      path !== "/sales/new" &&
      pathname.startsWith(`${path}/`))
  );
}

/**
 * Splits permitted routes into role-optimized mobile bottom bar primary slots and More sheet links.
 */
export function buildMobileOwnerNav(user, hasPermission) {
  const permitted = getOwnerNavItems(hasPermission);
  const byPath = new Map(permitted.map((item) => [item.path, item]));
  const role = (user?.role || "").toUpperCase();

  const primaryPaths =
    role === "CASHIER"
      ? ["/dashboard", "/sales/new", "/sales"]
      : ["/dashboard", "/products", "/sales/new", "/customers"];

  const primaryItems = primaryPaths
    .map((p) => byPath.get(p))
    .filter(Boolean);

  const primarySet = new Set(primaryItems.map((item) => item.path));
  const moreItems = permitted.filter((item) => !primarySet.has(item.path));

  return { primaryItems, moreItems };
}
