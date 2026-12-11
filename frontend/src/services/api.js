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
  localStorage.removeItem("activeStoreId");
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

// Request interceptor: attach JWT + active tenant store header (SM3.5)
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("accessToken");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    const activeStoreId = localStorage.getItem("activeStoreId");
    if (activeStoreId) {
      config.headers["X-Tenant-ID"] = activeStoreId;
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
        return Promise.reject(refreshError);
      }
    }
    return Promise.reject(error);
  }
);

// Phase 2B / 2C / SM7 / SM9 API helpers
export const getOnboardingConfig = () =>
  api.get("/api/auth/onboarding/config/", { skipAuthRedirect: true });

export const registerAccount = (payload, idempotencyKey = null) =>
  api.post("/api/auth/register/", payload, {
    skipAuthRedirect: true,
    headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {},
  });

export const submitRecoveryRequest = (payload) =>
  api.post("/api/auth/recovery-requests/", payload, { skipAuthRedirect: true });

export const completeSupportRecovery = (payload) =>
  api.post("/api/auth/recovery-requests/complete/", payload, { skipAuthRedirect: true });

export const verifyInitialOtp = (payload) =>
  api.post("/api/auth/verify/", payload, { skipAuthRedirect: true });

export const resendInitialOtp = (payload) =>
  api.post("/api/auth/verify/resend/", payload, { skipAuthRedirect: true });

export const requestSecondaryVerification = (payload) =>
  api.post("/api/auth/identity/verify/request/", payload);

export const confirmSecondaryVerification = (payload) =>
  api.post("/api/auth/identity/verify/confirm/", payload);

export const issueGoogleChallenge = (payload) =>
  api.post("/api/auth/google/challenge/", payload, { skipAuthRedirect: true });

export const googleAuth = (payload) =>
  api.post("/api/auth/google/", payload, { skipAuthRedirect: true });

export const linkGoogleAccount = (payload) =>
  api.post("/api/auth/google/link/", payload);

export const unlinkGoogleAccount = () =>
  api.post("/api/auth/google/unlink/", {});

export const getIdentityStatus = () => api.get("/api/auth/identity/");

export const checkShopSlug = (params) =>
  api.get("/api/onboarding/check-slug/", { params });

export const provisionShop = (payload, idempotencyKey) =>
  api.post("/api/onboarding/shop/", payload, {
    headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {},
  });

export const getStoreEntitlements = () => api.get("/api/auth/entitlements/");

export const getStoreNotifications = () => api.get("/api/notifications/");
export const markNotificationRead = (id) =>
  api.post(`/api/notifications/${id}/read/`, {});
export const markAllNotificationsRead = () =>
  api.post("/api/notifications/read-all/", {});

export const getInvoicePayments = (invoiceId) =>
  api.get(`/api/invoices/${invoiceId}/payments/`);

export const collectInvoicePayment = (invoiceId, payload, config = {}) =>
  api.post(`/api/invoices/${invoiceId}/payments/`, payload, config);

export default api;
