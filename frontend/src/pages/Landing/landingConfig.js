export const ONBOARDING_ROUTES = {
  login: "/login",
  register: "/register",
  startTrial: "/register",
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

export const FAQ_ITEMS = [
  {
    id: "what-is-kanakku",
    question: "What is KANAKKU?",
    answer:
      "KANAKKU is a cloud-based retail business management platform that helps shops manage billing, inventory, sales, customers and everyday operations in one place.",
  },
  {
    id: "who-can-use",
    question: "Who can use KANAKKU?",
    answer:
      "KANAKKU is designed for clothing, textile, boutique, fashion and other retail shops.",
  },
  {
    id: "inventory-and-billing",
    question: "Can I manage my inventory and billing together?",
    answer:
      "Yes. Billing and inventory workflows are connected so shop owners can manage sales and stock from one platform.",
  },
  {
    id: "cloud-based",
    question: "Is KANAKKU cloud-based?",
    answer:
      "KANAKKU is designed as a cloud-based platform. Users can access their shop management workspace online.",
  },
  {
    id: "gst-optional",
    question: "Does KANAKKU support GST and non-GST billing?",
    answer:
      "GST is optional. Shops can configure the billing settings that apply to their business.",
  },
  {
    id: "free-trial",
    question: "Is there a free trial?",
    answer:
      "Yes. New shops receive a 14-day Premium trial after successful shop setup. No credit card is required.",
  },
  {
    id: "upgrade-later",
    question: "Can I upgrade my plan later?",
    answer:
      "The plan structure is designed to let a shop move to a higher plan as its requirements grow once published pricing and plan configurations are confirmed.",
  },
  {
    id: "create-account",
    question: "How do I create an account?",
    answer:
      "Use Register or Start Free Trial and follow the self-service registration and shop setup process.",
  },
  {
    id: "access-account",
    question: "How do I access my account?",
    answer:
      "Use the Login link in the navigation to open the existing /login route.",
  },
];
