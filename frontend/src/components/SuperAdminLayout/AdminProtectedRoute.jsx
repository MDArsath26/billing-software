import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { getAdminSessionUser } from "../../services/adminApi";

const AdminProtectedRoute = ({ children }) => {
  const location = useLocation();
  const adminUser = getAdminSessionUser();

  if (!adminUser || !adminUser.is_platform_admin) {
    return (
      <Navigate
        to="/super-admin/login"
        replace
        state={{ from: location }}
      />
    );
  }

  return children;
};

export default AdminProtectedRoute;
