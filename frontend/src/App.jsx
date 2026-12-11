import { BrowserRouter as Router, Navigate, Route, Routes } from "react-router-dom";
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
import { ToastProvider } from "./components/ui";
import "./App.css";

const ProtectedRoute = ({ children }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return <div className="loading-screen">Loading Kanakku...</div>;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (user.requires_shop_setup) {
    return <Navigate to="/onboarding/shop-setup" replace />;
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
            <Route path="/products" element={<ProductList />} />
            <Route path="/products/new" element={<ProductForm />} />
            <Route path="/products/:id" element={<ProductForm />} />
            <Route path="/inventory" element={<InventoryPage />} />
            <Route path="/customers" element={<CustomerList />} />
            <Route path="/sales" element={<InvoiceList />} />
            <Route path="/sales/new" element={<InvoiceForm />} />
            <Route path="/sales/:id" element={<InvoiceForm />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/staff" element={<StaffManagement />} />
            <Route path="/settings" element={<Settings />} />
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
