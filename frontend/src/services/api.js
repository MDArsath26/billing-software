import axios from "axios";

const API_BASE_URL = import.meta.env?.VITE_API_URL || "http://127.0.0.1:8000";

const PUBLIC_PATHS = [
  "/",
  "/login",
  "/super-admin/login",
  "/register",
  "/forgot-password",
  "/reset-password",
];

export function isPublicRoute(pathname = "/") {
  const normalized = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
  return PUBLIC_PATHS.includes(normalized);
}

export function clearShopAuthTokens() {
  localStorage.removeItem("accessToken");
  localStorage.removeItem("refreshToken");
}

function isDefinitiveAuthRejection(statusCode) {
  return statusCode === 400 || statusCode === 401 || statusCode === 403;
}

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

// Request interceptor to add token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("accessToken");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor to handle token refresh cleanly without breaking public routes or transient outages
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const shouldSkipRedirect =
      Boolean(originalRequest?.skipAuthRedirect) ||
      isPublicRoute(window.location.pathname);

    if (error.response?.status === 401 && originalRequest && !originalRequest._retry) {
      originalRequest._retry = true;
      const refreshToken = localStorage.getItem("refreshToken");

      if (!refreshToken) {
        clearShopAuthTokens();
        if (!shouldSkipRedirect) {
          window.location.href = "/login";
        }
        return Promise.reject(error);
      }

      try {
        const response = await axios.post(`${API_BASE_URL}/api/auth/refresh/`, {
          refresh: refreshToken,
        });
        const { access } = response.data;
        localStorage.setItem("accessToken", access);
        api.defaults.headers.common["Authorization"] = `Bearer ${access}`;
        return api(originalRequest);
      } catch (refreshError) {
        const refreshStatus = refreshError?.response?.status;
        if (isDefinitiveAuthRejection(refreshStatus)) {
          clearShopAuthTokens();
          if (!shouldSkipRedirect) {
            window.location.href = "/login";
          }
        }
        // On network errors, timeouts, or 5xx responses, preserve stored tokens.
        return Promise.reject(refreshError);
      }
    }
    return Promise.reject(error);
  }
);

export default api;
