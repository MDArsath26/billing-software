import axios from "axios";

const API_BASE_URL = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export const ADMIN_STORAGE_KEYS = {
  ACCESS: "adminAccessToken",
  REFRESH: "adminRefreshToken",
  USER: "adminUser",
};

export function decodeJwtPayload(token) {
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return null;
    const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64 + "=".repeat((4 - (base64.length % 4)) % 4);
    return JSON.parse(atob(padded));
  } catch {
    return null;
  }
}

export function clearAdminSession() {
  localStorage.removeItem(ADMIN_STORAGE_KEYS.ACCESS);
  localStorage.removeItem(ADMIN_STORAGE_KEYS.REFRESH);
  localStorage.removeItem(ADMIN_STORAGE_KEYS.USER);
}

export function getAdminSessionUser() {
  const token = localStorage.getItem(ADMIN_STORAGE_KEYS.ACCESS);
  if (!token) return null;
  const payload = decodeJwtPayload(token);
  if (!payload || !payload.is_platform_admin) return null;
  if (payload.exp && payload.exp * 1000 < Date.now()) {
    return null;
  }
  try {
    const storedUser = localStorage.getItem(ADMIN_STORAGE_KEYS.USER);
    return storedUser
      ? JSON.parse(storedUser)
      : {
          username: payload.username || "Admin",
          email: payload.email || "",
          is_platform_admin: true,
          role: payload.role || "SUPER_ADMIN",
        };
  } catch {
    return {
      username: payload.username || "Admin",
      email: payload.email || "",
      is_platform_admin: true,
      role: payload.role || "SUPER_ADMIN",
    };
  }
}

const adminApi = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

adminApi.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem(ADMIN_STORAGE_KEYS.ACCESS);
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

adminApi.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (
      error.response &&
      error.response.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !originalRequest.url?.includes("/api/admin/auth/login/")
    ) {
      originalRequest._retry = true;
      const refreshToken = localStorage.getItem(ADMIN_STORAGE_KEYS.REFRESH);
      if (refreshToken) {
        try {
          const res = await axios.post(`${API_BASE_URL}/api/admin/auth/refresh/`, {
            refresh: refreshToken,
          });
          const { access } = res.data;
          localStorage.setItem(ADMIN_STORAGE_KEYS.ACCESS, access);
          originalRequest.headers.Authorization = `Bearer ${access}`;
          return adminApi(originalRequest);
        } catch {
          clearAdminSession();
          window.location.href = "/super-admin/login";
          return Promise.reject(error);
        }
      } else {
        clearAdminSession();
        window.location.href = "/super-admin/login";
      }
    }
    return Promise.reject(error);
  }
);

export default adminApi;
