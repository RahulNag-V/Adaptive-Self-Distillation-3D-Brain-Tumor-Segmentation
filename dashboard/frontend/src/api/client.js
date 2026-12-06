/**
 * NeuroSeg 3D - API Base Client
 * Uses configurable VITE_API_BASE_URL environment variable.
 */

const RAW_API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
const ALLOW_LOCAL_PREVIEW_API = import.meta.env.VITE_ALLOW_LOCAL_PREVIEW_API === 'true';

function resolveApiBaseUrl() {
  if (import.meta.env.DEV) {
    return RAW_API_BASE_URL || 'http://127.0.0.1:8000';
  }
  if (!RAW_API_BASE_URL) {
    return '';
  }
  const isLocalhost = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(RAW_API_BASE_URL);
  if (isLocalhost && !ALLOW_LOCAL_PREVIEW_API) {
    return '';
  }
  if (!RAW_API_BASE_URL.startsWith('https://') && !ALLOW_LOCAL_PREVIEW_API) {
    return '';
  }
  return RAW_API_BASE_URL;
}

const API_BASE_URL = resolveApiBaseUrl();

export function getApiConfigError() {
  if (import.meta.env.DEV) return null;
  if (!RAW_API_BASE_URL) {
    return 'Production backend API URL (VITE_API_BASE_URL) is not configured.';
  }
  const isLocalhost = /^https?:\/\/(localhost|127\.0\.0.1)(:\d+)?$/i.test(RAW_API_BASE_URL);
  if (isLocalhost && !ALLOW_LOCAL_PREVIEW_API) {
    return 'Production build cannot use a localhost backend URL (VITE_API_BASE_URL). Configure an HTTPS backend endpoint.';
  }
  if (!RAW_API_BASE_URL.startsWith('https://') && !ALLOW_LOCAL_PREVIEW_API) {
    return 'Production backend API URL (VITE_API_BASE_URL) must use HTTPS.';
  }
  return null;
}

let authTokenProvider = null;

export function setAuthTokenProvider(providerFn) {
  authTokenProvider = typeof providerFn === 'function' ? providerFn : null;
}

export async function request(endpoint, options = {}) {
  const configError = getApiConfigError();
  if (configError) {
    const err = new Error(configError);
    err.status = 500;
    throw err;
  }
  const url = `${API_BASE_URL}${endpoint}`;
  const headers = {
    ...options.headers,
  };
  if (!headers.Authorization && !headers.authorization && authTokenProvider) {
    try {
      const token = await authTokenProvider();
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
    } catch {
      // Proceed without token if Clerk token retrieval is unavailable
    }
  }
  const config = {
    ...options,
    headers,
  };

  try {
    const response = await fetch(url, config);
    if (!response.ok) {
      let errorMessage = `HTTP error ${response.status}`;
      let errorData = null;
      try {
        errorData = await response.json();
        if (typeof errorData.detail === 'string') {
          errorMessage = errorData.detail;
        } else if (errorData.detail && typeof errorData.detail === 'object') {
          errorMessage = errorData.detail.message || errorData.detail.error || JSON.stringify(errorData.detail);
        } else if (errorData.message) {
          errorMessage = errorData.message;
        }
      } catch {
        // Response was not JSON
      }
      const error = new Error(errorMessage);
      error.status = response.status;
      error.data = errorData;
      throw error;
    }
    return await response.json();
  } catch (err) {
    if (err.name === 'AbortError' || err.name === 'TimeoutError') {
      const timeoutErr = new Error('Request timed out while communicating with the Neuro Resonence AI backend server.');
      timeoutErr.status = 408;
      throw timeoutErr;
    }
    if (err.name === 'TypeError' && err.message.includes('Failed to fetch')) {
      const connErr = new Error('Cannot connect to Neuro Resonence AI backend server. Please verify backend is running on ' + API_BASE_URL);
      connErr.status = 503;
      throw connErr;
    }
    throw err;
  }
}

export const client = {
  get: async (endpoint) => {
    const data = await request(endpoint, { method: 'GET' });
    return { data };
  },
  post: async (endpoint, body) => {
    const data = await request(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    return { data };
  },
};

export default client;
export { API_BASE_URL };
