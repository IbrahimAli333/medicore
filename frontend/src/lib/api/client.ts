import axios, {
  type AxiosInstance,
  type AxiosRequestConfig,
  type AxiosResponse,
  AxiosHeaders,
  AxiosError,
} from "axios";

import { env } from "@/config/env";
import { routes } from "@/config/routes";

import { type ApiErrorPayload } from "./types";

const API_V1_PREFIX = "/api/v1";
const CSRF_COOKIE_NAME = "hms_csrf";
const CSRF_HEADER_NAME = "X-CSRF-Token";
const UNSAFE_METHODS = new Set(["post", "put", "patch", "delete"]);

export function resolveApiBaseUrl(rawApiUrl: string = env.apiUrl): string {
  const normalized = rawApiUrl.trim().replace(/\/+$/, "");
  if (!normalized) return API_V1_PREFIX;
  return normalized.endsWith(API_V1_PREFIX)
    ? normalized
    : `${normalized}${API_V1_PREFIX}`;
}

export const apiBaseUrl = resolveApiBaseUrl();

function joinRequestUrl(baseUrl: string | undefined, path: string | undefined): string {
  if (!baseUrl) return path ?? "";
  if (!path) return baseUrl;
  return `${baseUrl.replace(/\/+$/, "")}/${path.replace(/^\/+/, "")}`;
}

/**
 * Shared axios instance. Adds:
 *  - Base URL from env
 *  - JSON defaults
 *  - httpOnly session-cookie credentials
 *  - Normalized error envelope so call sites only handle `ApiError`
 */
export const apiClient: AxiosInstance = axios.create({
  baseURL: apiBaseUrl,
  withCredentials: true,
  timeout: 15_000,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

function redirectToLogin(): void {
  setActiveHospitalId(null);
  if (typeof window === "undefined") return;
  const currentPath = `${window.location.pathname}${window.location.search}`;
  window.dispatchEvent(new CustomEvent("hms:auth-expired"));
  if (window.location.pathname === routes.login) return;
  const loginUrl = new URL(routes.login, window.location.origin);
  loginUrl.searchParams.set("next", currentPath);
  window.location.assign(loginUrl.toString());
}

/** Detail the API returns while the signed-in user still has a temporary password. */
export const PASSWORD_CHANGE_REQUIRED_DETAIL = "Password change required";

function redirectToChangePassword(): void {
  if (typeof window === "undefined") return;
  if (window.location.pathname === routes.changePassword) return;
  const changeUrl = new URL(routes.changePassword, window.location.origin);
  changeUrl.searchParams.set("next", `${window.location.pathname}${window.location.search}`);
  window.location.assign(changeUrl.toString());
}

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const cookie = document.cookie
    .split("; ")
    .find((entry) => entry.startsWith(`${name}=`));
  return cookie ? decodeURIComponent(cookie.split("=").slice(1).join("=")) : null;
}

let activeHospitalId: string | null = null;
export function setActiveHospitalId(id: string | null): void {
  activeHospitalId = id;
}

apiClient.interceptors.request.use((config) => {
  const headers = AxiosHeaders.from(config.headers);
  if (activeHospitalId) {
    headers.set("X-Hospital-Id", activeHospitalId);
  }
  if (config.method && UNSAFE_METHODS.has(config.method.toLowerCase())) {
    const csrfToken = readCookie(CSRF_COOKIE_NAME);
    if (csrfToken) {
      headers.set(CSRF_HEADER_NAME, csrfToken);
    }
  }
  config.headers = headers;
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiErrorPayload>) => {
    const status = error.response?.status ?? 0;
    const payload = error.response?.data;
    const detail = payload?.detail;
    const requestUrl = error.config?.url ?? "";
    const isLoginRequest = requestUrl.includes("/auth/login");
    const resolvedRequestUrl = joinRequestUrl(error.config?.baseURL, error.config?.url);
    if (status === 401 && !isLoginRequest) {
      redirectToLogin();
    }
    if (status === 403 && detail === PASSWORD_CHANGE_REQUIRED_DETAIL) {
      redirectToChangePassword();
    }
    const validationMessages = Array.isArray(detail)
      ? detail.map((item) => {
          const field = item.loc?.filter((part) => part !== "body").join(".");
          return field ? `${field}: ${item.msg}` : item.msg;
        })
      : undefined;
    const networkMessage = !error.response
      ? `Cannot reach the backend at ${apiBaseUrl}. Check NEXT_PUBLIC_API_URL, backend health, and CORS for this frontend origin.`
      : undefined;
    const loginMessage =
      status === 401 && isLoginRequest ? "Invalid email or password." : undefined;
    return Promise.reject({
      status,
      message:
        loginMessage ??
        payload?.message ??
        (typeof detail === "string" ? detail : undefined) ??
        validationMessages?.[0] ??
        (error.code === "ECONNABORTED"
          ? "The backend did not respond before the login request timed out."
          : undefined) ??
        networkMessage ??
        (error.message === "Network Error" ? undefined : error.message) ??
        "An unexpected network error occurred.",
      details:
        payload?.details ??
        validationMessages ??
        (!error.response && resolvedRequestUrl ? [`Request URL: ${resolvedRequestUrl}`] : undefined),
    });
  },
);

export async function apiGet<T>(
  url: string,
  config?: AxiosRequestConfig,
): Promise<T> {
  const res: AxiosResponse<T> = await apiClient.get(url, config);
  return res.data;
}

export async function apiPost<T, B = unknown>(
  url: string,
  body?: B,
  config?: AxiosRequestConfig,
): Promise<T> {
  const res: AxiosResponse<T> = await apiClient.post(url, body, config);
  return res.data;
}

export async function apiPut<T, B = unknown>(
  url: string,
  body?: B,
  config?: AxiosRequestConfig,
): Promise<T> {
  const res: AxiosResponse<T> = await apiClient.put(url, body, config);
  return res.data;
}

export async function apiPatch<T, B = unknown>(
  url: string,
  body?: B,
  config?: AxiosRequestConfig,
): Promise<T> {
  const res: AxiosResponse<T> = await apiClient.patch(url, body, config);
  return res.data;
}

export async function apiDelete<T = void>(
  url: string,
  config?: AxiosRequestConfig,
): Promise<T> {
  const res: AxiosResponse<T> = await apiClient.delete(url, config);
  return res.data;
}
