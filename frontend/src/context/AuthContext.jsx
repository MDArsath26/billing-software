import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import api, { clearShopAuthTokens, googleAuth } from "../services/api";

const AuthContext = createContext();

// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => useContext(AuthContext);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const syncUserState = useCallback((userData) => {
    if (userData?.active_store_id) {
      localStorage.setItem("activeStoreId", userData.active_store_id);
    } else {
      localStorage.removeItem("activeStoreId");
    }
    setUser(userData || null);
  }, []);

  const refreshUser = useCallback(async () => {
    const token = localStorage.getItem("accessToken");
    if (!token) {
      setUser(null);
      return null;
    }
    const response = await api.get("/api/auth/me/", { skipAuthRedirect: true });
    syncUserState(response.data);
    return response.data;
  }, [syncUserState]);

  useEffect(() => {
    const checkAuth = async () => {
      const token = localStorage.getItem("accessToken");
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        await refreshUser();
      } catch (error) {
        const statusCode = error?.response?.status;
        if (statusCode === 401 || statusCode === 403) {
          clearShopAuthTokens();
        }
        setUser(null);
      } finally {
        setLoading(false);
      }
    };
    checkAuth();
  }, [refreshUser]);

  const completeTokenAuth = useCallback(
    (authData, fallbackUsername = "") => {
      const { access, refresh, user: userData } = authData;
      if (access) localStorage.setItem("accessToken", access);
      if (refresh) localStorage.setItem("refreshToken", refresh);
      const resolved = userData || { username: fallbackUsername };
      syncUserState(resolved);
      return resolved;
    },
    [syncUserState]
  );

  const login = async (username, password, extra = undefined) => {
    const response = await api.post(
      "/api/auth/login/",
      { username, password, ...(extra || {}) },
      { skipAuthRedirect: true }
    );
    return completeTokenAuth(response.data, username);
  };

  const loginWithGoogle = async (idToken, nonce = null) => {
    const payload = nonce ? { id_token: idToken, nonce } : { id_token: idToken };
    const response = await googleAuth(payload);
    return completeTokenAuth(response.data);
  };

  const switchStore = async (storeId) => {
    localStorage.setItem("activeStoreId", storeId);
    return refreshUser();
  };

  const hasPermission = useCallback(
    (permCode) => {
      if (!user) return false;
      if (user.role === "OWNER") return true;
      if (Array.isArray(user.permissions)) {
        return user.permissions.includes(permCode);
      }
      return false;
    },
    [user]
  );

  const logout = () => {
    clearShopAuthTokens();
    setUser(null);
  };

  const value = {
    user,
    loading,
    login,
    loginWithGoogle,
    completeTokenAuth,
    refreshUser,
    switchStore,
    hasPermission,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
