import { BrowserRouter as Router, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Layout from "./components/Layout/Layout";
import Login from "./pages/Login/Login";
import LandingPage from "./pages/Landing/LandingPage";
import "./App.css";

// Protected Route Component
const ProtectedRoute = ({ children }) => {
  const { user, loading } = useAuth();
  
  if (loading) {
    return <div className="loading-screen">Loading...</div>;
  }
  
  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return children;
};

import InvoiceList from "./pages/Sales/InvoiceList";
import InvoiceForm from "./pages/Sales/InvoiceForm";
import Dashboard from "./pages/Dashboard/Dashboard";
import ProductList from "./pages/Products/ProductList";
import ProductForm from "./pages/Products/ProductForm";
import CustomerList from "./pages/Customers/CustomerList";
import Reports from "./pages/Reports/Reports.jsx";
import Settings from "./pages/Settings/Settings";
import AdminLogin from "./pages/SuperAdmin/AdminLogin";
import AdminDashboard from "./pages/SuperAdmin/AdminDashboard";
import ShopManagement from "./pages/SuperAdmin/ShopManagement";
import ShopDetail from "./pages/SuperAdmin/ShopDetail";
import PlanManager from "./pages/SuperAdmin/PlanManager";
import AuditLogs from "./pages/SuperAdmin/AuditLogs";
import PlatformSettings from "./pages/SuperAdmin/PlatformSettings";
import AdminLayout from "./components/SuperAdminLayout/AdminLayout";
import AdminProtectedRoute from "./components/SuperAdminLayout/AdminProtectedRoute";

function App() {
  return (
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
            <Route path="audit" element={<AuditLogs />} />
            <Route path="settings" element={<PlatformSettings />} />
          </Route>

          {/* Public Landing Page */}
          <Route path="/" element={<LandingPage />} />

          {/* Store Owner / POS Routes */}
          <Route path="/login" element={<Login />} />

          <Route
            element={
              <ProtectedRoute>
                <Layout />
              </ProtectedRoute>
            }
          >
            <Route path="/dashboard" element={<Dashboard />} />

            {/* Product Routes */}
            <Route path="/products" element={<ProductList />} />
            <Route path="/products/new" element={<ProductForm />} />
            <Route path="/products/:id" element={<ProductForm />} />

            {/* Customer Routes */}
            <Route path="/customers" element={<CustomerList />} />

            {/* Sales Routes */}
            <Route path="/sales" element={<InvoiceList />} />
            <Route path="/sales/new" element={<InvoiceForm />} />
            <Route path="/sales/:id" element={<InvoiceForm />} />

            {/* Reports */}
            <Route path="/reports" element={<Reports />} />

            {/* Settings */}
            <Route path="/settings" element={<Settings />} />
          </Route>

          {/* Catch all for unknown routes */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </Router>
  );
}

export default App;
