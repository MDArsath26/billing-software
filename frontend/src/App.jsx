import { BrowserRouter as Router, Link, Navigate, Route, Routes } from "react-router-dom";
import { Shield } from "lucide-react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Layout from "./components/Layout/Layout";
import Login from "./pages/Login/Login";
import Register from "./pages/Auth/Register";
import ForgotPassword from "./pages/Auth/ForgotPassword";
import ResetPassword from "./pages/Auth/ResetPassword";
import ShopSetupWizard from "./pages/Auth/ShopSetupWizard";
import LandingPage from "./pages/Landing/LandingPage";
import InvoiceList from "./pages/Sales/InvoiceList";
import InvoiceForm from "./pages/Sales/InvoiceForm";
import Dashboard from "./pages/Dashboard/Dashboard";
import ProductList from "./pages/Products/ProductList";
import ProductForm from "./pages/Products/ProductForm";
import InventoryPage from "./pages/Inventory/InventoryPage";
import CustomerList from "./pages/Customers/CustomerList";
import Reports from "./pages/Reports/Reports.jsx";
import StaffManagement from "./pages/Staff/StaffManagement";
import Settings from "./pages/Settings/Settings";
import HelpAndData from "./pages/Help/HelpAndData";
import AdminLogin from "./pages/SuperAdmin/AdminLogin";
import AdminDashboard from "./pages/SuperAdmin/AdminDashboard";
import ShopManagement from "./pages/SuperAdmin/ShopManagement";
import ShopDetail from "./pages/SuperAdmin/ShopDetail";
import PlanManager from "./pages/SuperAdmin/PlanManager";
import AuditLogs from "./pages/SuperAdmin/AuditLogs";
import PlatformSettings from "./pages/SuperAdmin/PlatformSettings";
import SupportTickets from "./pages/SuperAdmin/SupportTickets";
import RecoveryQueue from "./pages/SuperAdmin/RecoveryQueue";
import AdminLayout from "./components/SuperAdminLayout/AdminLayout";
import AdminProtectedRoute from "./components/SuperAdminLayout/AdminProtectedRoute";
import { EmptyState, ToastProvider } from "./components/ui";
import "./App.css";

const ProtectedRoute = ({ children, requiredPermission = null }) => {
  const { user, loading, hasPermission } = useAuth();

  if (loading) {
    return <div className="loading-screen">Loading Kanakku...</div>;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (user.requires_shop_setup) {
    return <Navigate to="/onboarding/shop-setup" replace />;
  }

  if (requiredPermission && !hasPermission(requiredPermission)) {
    return (
      <div className="page-container">
        <div className="card p-6">
          <EmptyState
            icon={Shield}
            title="Access Restricted"
            description="Your current role does not have permission to access this section."
            action={
              <Link to="/dashboard" className="btn btn-gold">
                Back to Dashboard
              </Link>
            }
          />
        </div>
      </div>
    );
  }

  return children;
};

const OnboardingRoute = ({ children }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return <div className="loading-screen">Loading Kanakku...</div>;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (!user.requires_shop_setup) {
    return <Navigate to="/dashboard" replace />;
  }

  return children;
};

function App() {
  return (
    <ToastProvider>
      <Router>
        <AuthProvider>
        <Routes>
          {/* Super Admin Portal Routes */}
          <Route path="/super-admin/login" element={<AdminLogin />} />
          <Route
            path="/super-admin"
            element={
              <AdminProtectedRoute>
                <AdminLayout />
              </AdminProtectedRoute>
            }
          >
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<AdminDashboard />} />
            <Route path="shops" element={<ShopManagement />} />
            <Route path="shops/:id" element={<ShopDetail />} />
            <Route path="plans" element={<PlanManager />} />
            <Route path="support" element={<SupportTickets />} />
            <Route path="recovery" element={<RecoveryQueue />} />
            <Route path="audit" element={<AuditLogs />} />
            <Route path="settings" element={<PlatformSettings />} />
          </Route>

          {/* Public Landing & Auth Routes */}
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />
          <Route
            path="/onboarding/shop-setup"
            element={
              <OnboardingRoute>
                <ShopSetupWizard />
              </OnboardingRoute>
            }
          />

          {/* Store Owner / POS Routes */}
          <Route
            element={
              <ProtectedRoute>
                <Layout />
              </ProtectedRoute>
            }
          >
            <Route path="/dashboard" element={<Dashboard />} />
            <Route
              path="/products"
              element={
                <ProtectedRoute requiredPermission="products.read">
                  <ProductList />
                </ProtectedRoute>
              }
            />
            <Route
              path="/products/new"
              element={
                <ProtectedRoute requiredPermission="products.write">
                  <ProductForm />
                </ProtectedRoute>
              }
            />
            <Route
              path="/products/:id"
              element={
                <ProtectedRoute requiredPermission="products.write">
                  <ProductForm />
                </ProtectedRoute>
              }
            />
            <Route
              path="/inventory"
              element={
                <ProtectedRoute requiredPermission="inventory.read">
                  <InventoryPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/customers"
              element={
                <ProtectedRoute requiredPermission="customers.read">
                  <CustomerList />
                </ProtectedRoute>
              }
            />
            <Route
              path="/sales"
              element={
                <ProtectedRoute requiredPermission="invoices.read">
                  <InvoiceList />
                </ProtectedRoute>
              }
            />
            <Route
              path="/sales/new"
              element={
                <ProtectedRoute requiredPermission="invoices.create">
                  <InvoiceForm />
                </ProtectedRoute>
              }
            />
            <Route
              path="/sales/:id"
              element={
                <ProtectedRoute requiredPermission="invoices.read">
                  <InvoiceForm />
                </ProtectedRoute>
              }
            />
            <Route
              path="/reports"
              element={
                <ProtectedRoute requiredPermission="reports.sales">
                  <Reports />
                </ProtectedRoute>
              }
            />
            <Route
              path="/staff"
              element={
                <ProtectedRoute requiredPermission="staff.read">
                  <StaffManagement />
                </ProtectedRoute>
              }
            />
            <Route
              path="/settings"
              element={
                <ProtectedRoute requiredPermission="settings.read">
                  <Settings />
                </ProtectedRoute>
              }
            />
            <Route path="/help" element={<HelpAndData />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
      </Router>
    </ToastProvider>
  );
}

export default App;
