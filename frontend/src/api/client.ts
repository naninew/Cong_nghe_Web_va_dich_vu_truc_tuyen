import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios';

interface RetryableConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
  _retryCount?: number;
}

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
});

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const refreshToken = localStorage.getItem('memora_refresh_token');
  if (!refreshToken) return null;

  if (!refreshPromise) {
    refreshPromise = axios
      .post(
        '/api/v1/auth/refresh',
        { refresh_token: refreshToken },
        { timeout: 10000, headers: { 'Content-Type': 'application/json' } }
      )
      .then((res) => {
        const newAccess = res.data?.access_token as string | undefined;
        if (newAccess) {
          localStorage.setItem('memora_access_token', newAccess);
          return newAccess;
        }
        return null;
      })
      .catch(() => null)
      .finally(() => {
        refreshPromise = null;
      });
  }

  return refreshPromise;
}

function clearAuthAndRedirect() {
  localStorage.removeItem('memora_access_token');
  localStorage.removeItem('memora_refresh_token');
  if (window.location.pathname !== '/login') {
    window.location.href = '/login';
  }
}

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('memora_access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as RetryableConfig | undefined;
    if (!config) return Promise.reject(error);

    const status = error.response?.status;
    const url = config.url || '';

    // Auto-refresh JWT on 401 (skip login/register/refresh endpoints)
    if (
      status === 401 &&
      !config._retry &&
      !url.includes('/auth/login') &&
      !url.includes('/auth/register') &&
      !url.includes('/auth/refresh')
    ) {
      config._retry = true;
      const newToken = await refreshAccessToken();
      if (newToken) {
        config.headers.Authorization = `Bearer ${newToken}`;
        return api(config);
      }
      clearAuthAndRedirect();
      return Promise.reject(error);
    }

    // Exponential backoff retry for transient 429/503 or network timeouts on idempotent requests
    const isTransient = status === 429 || status === 503 || error.code === 'ECONNABORTED';
    const isIdempotent = (config.method || 'get').toLowerCase() === 'get';
    const retryCount = config._retryCount ?? 0;

    if (isTransient && isIdempotent && retryCount < 2) {
      config._retryCount = retryCount + 1;
      const delayMs = 350 * Math.pow(2, retryCount);
      await new Promise((resolve) => setTimeout(resolve, delayMs));
      return api(config);
    }

    return Promise.reject(error);
  }
);

export default api;
