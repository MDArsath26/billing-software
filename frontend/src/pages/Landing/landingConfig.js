export const ONBOARDING_ROUTES = {
  login: "/login",
  register: import.meta.env.VITE_PUBLIC_REGISTER_ROUTE || "/register",
  startTrial:
    import.meta.env.VITE_PUBLIC_TRIAL_ROUTE ||
    import.meta.env.VITE_PUBLIC_REGISTER_ROUTE ||
    "/register",
};

export const NAV_ITEMS = [
  { label: "Home", href: "/#home" },
  { label: "Features", href: "/#features" },
  { label: "How It Works", href: "/#how-it-works" },
  { label: "Pricing", href: "/#pricing" },
];

export const FEATURE_ITEMS = [
  {
    id: "pos-billing",
    icon: "Receipt",
    tag: "POS & New Sale",
    title: "Fast, organised billing",
    description:
      "Create customer bills, process sales and keep everyday transactions organised with a simple POS workflow.",
  },
  {
    id: "products-categories",
    icon: "Tags",
    tag: "Products & Categories",
    title: "Keep your catalogue organised",
    description:
      "Add and organise products and categories so your shop catalogue is easy to manage.",
  },
  {
    id: "inventory-stock",
    icon: "Boxes",
    tag: "Inventory & Stock",
    title: "Stay on top of stock",
    description:
      "Track product stock levels and identify low-stock items so you can manage inventory with greater clarity.",
  },
  {
    id: "invoices-records",
    icon: "FileText",
    tag: "Invoices",
    title: "Keep invoice records handy",
    description:
      "Create and access organised invoice records for your shop's sales.",
  },
  {
    id: "customer-management",
    icon: "Users",
    tag: "Customers",
    title: "Organise customer details",
    description:
      "Maintain customer information and purchase history in one place for easier day-to-day management.",
  },
  {
    id: "staff-roles",
    icon: "ShieldCheck",
    tag: "Staff Management",
    title: "Keep your team organised",
    description:
      "Manage staff accounts and role-based access according to the permissions enabled for your shop.",
  },
  {
    id: "reports-analytics",
    icon: "BarChart3",
    tag: "Reports & Analytics",
    title: "Understand business performance",
    description:
      "Review sales summaries and visual reports to get a clearer picture of your shop's business activity.",
  },
  {
    id: "returns",
    icon: "RotateCcw",
    tag: "Returns",
    title: "Manage returns with ease",
    description:
      "Keep product returns organised alongside your shop's sales records.",
  },
  {
    id: "shop-settings",
    icon: "SlidersHorizontal",
    tag: "Shop Settings",
    title: "Configure your shop",
    description:
      "Manage your shop profile and available business settings from one place.",
  },
];

export const WORKFLOW_NODES = [
  "Add Products",
  "Organise Categories",
  "Create a Bill",
  "Update Stock",
  "Review Sales",
];

export const HOW_IT_WORKS_STEPS = [
  {
    step: "01",
    title: "Create Your Account",
    description:
      "Choose Register or Start Free Trial and sign up with Email + password, Phone + password, or Google sign-in, then complete the required verification steps in the approved self-service onboarding flow.",
    badge: "Self-service signup",
  },
  {
    step: "02",
    title: "Set Up Your Shop",
    description:
      "Enter your shop details and complete setup. KANAKKU automatically creates your shop workspace and owner membership, and activates the 14-day Premium trial—no credit card or payment method required.",
    badge: "No card required",
  },
  {
    step: "03",
    title: "Start Managing",
    description:
      "After provisioning and trial activation, continue to the Shop Owner dashboard. Add products, create bills, track inventory and manage your shop from one platform.",
    badge: "Ready for billing",
  },
];

export const PRICING_PLANS = [
  {
    id: "free",
    name: "Free",
    monthlyPrice: 0,
    annualTotal: 0,
    positioning: "Start organising your shop",
    description: "Get started with the essentials and keep your core shop records in one place.",
    ctaLabel: "Start Free",
    highlighted: false,
    note: "Always available after trial",
  },
  {
    id: "starter",
    name: "Starter",
    monthlyPrice: 199,
    annualTotal: 1990,
    positioning: "Essential tools for everyday retail",
    description: "The next step for shops that need more everyday billing and operational capability.",
    ctaLabel: "Choose Starter",
    highlighted: false,
    note: "Proposed tier • Below ₹1,000/mo",
  },
  {
    id: "pro",
    name: "Pro",
    monthlyPrice: 499,
    annualTotal: 4990,
    positioning: "More room for a growing shop",
    description: "Expanded capability for clothing, textile, and retail shops managing growing daily volume.",
    ctaLabel: "Choose Pro",
    highlighted: true,
    note: "14-day Premium trial included",
  },
  {
    id: "enterprise",
    name: "Enterprise",
    monthlyPrice: 899,
    annualTotal: 8990,
    positioning: "Advanced shop operations",
    description: "A higher-tier option designed for shops with broader operational requirements.",
    ctaLabel: "Choose Enterprise",
    highlighted: false,
    note: "Configurable per shop",
  },
];

export const FAQ_ITEMS = [
  {
    id: "clothing-textile",
    question: "Is this software suitable for clothing and textile shops?",
    answer:
      "Yes. Billing Software is built specifically with clothing, textile, boutique, and independent retail shops in mind—supporting fast billing, categories, stock tracking, and everyday shop management.",
  },
  {
    id: "products-stock",
    question: "Can I manage products and stock?",
    answer:
      "Yes. Product organisation, categories, and inventory stock tracking are core parts of the shop-management workspace.",
  },
  {
    id: "customer-invoices",
    question: "Can I create customer invoices?",
    answer:
      "Yes. The POS and sales workflow supports creating customer bills, preserving invoice snapshots, and reviewing sales history.",
  },
  {
    id: "gst-optional",
    question: "Do I need GST enabled?",
    answer:
      "No. Shop-level GST is optional. Each shop can enable or disable GST in Shop Settings according to its applicable billing requirements.",
  },
  {
    id: "free-plan",
    question: "Is there a Free plan?",
    answer:
      "Yes. A ₹0 Free plan is part of the platform lineup, and when a 14-day Premium trial ends, accounts return to the applicable Free experience while retaining shop data.",
  },
  {
    id: "card-required",
    question: "Is a card required for the 14-day Premium trial?",
    answer:
      "No card or payment method is required to start the 14-day Premium trial, and no automatic charge occurs when the trial expires.",
  },
  {
    id: "upgrade-later",
    question: "Can I upgrade later?",
    answer:
      "Yes. The plan structure lets a shop move from Free to Starter, Pro, or Enterprise as operational needs grow once self-service subscription upgrades are enabled.",
  },
  {
    id: "create-account",
    question: "How do I create an account?",
    answer:
      "Public self-service onboarding (email + password, phone + password, or Google sign-in followed by automatic shop setup and trial activation) is being integrated via Register and Start Free Trial.",
  },
  {
    id: "access-account",
    question: "How do I access my existing account?",
    answer:
      "Click Login in the navigation bar to open the existing /login portal with your shop credentials.",
  },
];
