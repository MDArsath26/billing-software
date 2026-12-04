export const ONBOARDING_ROUTES = {
  login: "/login",
  // Set VITE_PUBLIC_REGISTER_ROUTE="/register" (or update this default) once the
  // public self-service onboarding route is implemented in App.jsx.
  register: import.meta.env.VITE_PUBLIC_REGISTER_ROUTE || null,
  startTrial:
    import.meta.env.VITE_PUBLIC_TRIAL_ROUTE ||
    import.meta.env.VITE_PUBLIC_REGISTER_ROUTE ||
    null,
};

export const NAV_ITEMS = [
  { label: "Home", href: "#home" },
  { label: "Features", href: "#features" },
  { label: "How It Works", href: "#how-it-works" },
  { label: "Pricing", href: "#pricing" },
];

export const FEATURE_ITEMS = [
  {
    id: "pos-billing",
    icon: "Receipt",
    tag: "POS & Billing",
    title: "Create bills with confidence",
    description:
      "Add products, adjust quantities, and generate clean customer bills from a fast point-of-sale screen built for counter checkouts.",
  },
  {
    id: "products-categories",
    icon: "Tags",
    tag: "Products & Categories",
    title: "Keep every item organised",
    description:
      "Maintain product details, categories, subcategories, pricing, and retail variants in one structured catalogue.",
  },
  {
    id: "inventory-stock",
    icon: "Boxes",
    tag: "Inventory & Stock",
    title: "Know what is in stock",
    description:
      "Track stock levels automatically as sales are recorded and surface low-stock items before shelves run dry.",
  },
  {
    id: "invoices-records",
    icon: "FileText",
    tag: "Invoices",
    title: "Find sales records fast",
    description:
      "Keep immutable invoice snapshots and transaction history organised for customer service, reprints, and daily reconciliation.",
  },
  {
    id: "customer-management",
    icon: "Users",
    tag: "Customers",
    title: "Keep customer details together",
    description:
      "Maintain customer profiles alongside purchase history so repeat visitors and retail regulars are easier to serve.",
  },
  {
    id: "staff-roles",
    icon: "ShieldCheck",
    tag: "Staff & Roles",
    title: "Give your team scoped access",
    description:
      "Support Owners, Managers, and Cashiers with role-based permissions tailored to day-to-day counter operations.",
  },
  {
    id: "reports-analytics",
    icon: "BarChart3",
    tag: "Reports & Analytics",
    title: "Understand shop performance",
    description:
      "Review sales summaries, trends, and visual reports without stitching spreadsheets together after closing.",
  },
  {
    id: "returns",
    icon: "RotateCcw",
    tag: "Returns",
    title: "Handle exchanges & returns cleanly",
    description:
      "Keep sales adjustments and returned items traceable within the same billing and stock workflow.",
  },
  {
    id: "shop-settings",
    icon: "SlidersHorizontal",
    tag: "Shop Settings",
    title: "Configure billing for your shop",
    description:
      "Set store profile details and enable or disable shop-level GST treatment depending on how your business bills.",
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
    title: "Create your account",
    description:
      "Choose Register or Start Free Trial and sign up with email + password, phone + password, or Google sign-in.",
    badge: "Self-service signup",
  },
  {
    step: "02",
    title: "Set up your shop",
    description:
      "Enter your shop name, retail category, address, contact details, and optional GST preference in one guided form.",
    badge: "GST optional",
  },
  {
    step: "03",
    title: "Automatic workspace & 14-day trial",
    description:
      "Your isolated shop workspace, owner membership, and 14-day Premium trial activate automatically—no card required.",
    badge: "Autopilot provisioning",
  },
  {
    step: "04",
    title: "Add products & issue bills",
    description:
      "Organise products and categories, create fast customer bills, and keep inventory updated automatically as sales happen.",
    badge: "Connected POS",
  },
  {
    step: "05",
    title: "Track sales & grow calmly",
    description:
      "Review invoices, low-stock alerts, and shop reports from your Shop Owner dashboard—and move up a plan only when ready.",
    badge: "Full visibility",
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
