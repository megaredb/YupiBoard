import axios, { type AxiosInstance, type InternalAxiosRequestConfig } from "axios";
import { z } from "zod";

export interface SessionTokens {
  accessToken: string;
  refreshToken: string | null;
}

/** Implemented by the auth feature; the client only reads and replaces tokens through it. */
export interface TokenStore {
  getAccessToken: () => string | null;
  getRefreshToken: () => string | null;
  save: (tokens: SessionTokens) => Promise<void>;
  clear: () => Promise<void>;
}

type SessionExpiredListener = () => void;

const REQUEST_TIMEOUT_MS = 15_000;
const AUTH_URL_PREFIX = "/api/v1/auth/";
const REFRESH_URL = `${AUTH_URL_PREFIX}refresh`;

const refreshResponseSchema = z.object({
  access_token: z.string(),
  refresh_token: z.string().nullish(),
});

export const apiClient: AxiosInstance = axios.create({
  withCredentials: true,
  timeout: REQUEST_TIMEOUT_MS,
});

let tokenStore: TokenStore | null = null;
let getLanguage: (() => string) | null = null;
let interceptorIds: { request: number; response: number } | null = null;
let refreshInFlight: Promise<void> | null = null;
const sessionExpiredListeners = new Set<SessionExpiredListener>();
const accountBannedListeners = new Set<SessionExpiredListener>();

/** Fires when the server explicitly rejects the refresh token (401/403), never on network errors. */
export function onSessionExpired(listener: SessionExpiredListener): () => void {
  sessionExpiredListeners.add(listener);
  return () => sessionExpiredListeners.delete(listener);
}

/** Fires when an active session is rejected with 403 because the user account was banned. */
export function onAccountBanned(listener: SessionExpiredListener): () => void {
  accountBannedListeners.add(listener);
  return () => accountBannedListeners.delete(listener);
}

function isAccountBannedResponse(error: unknown): boolean {
  if (!axios.isAxiosError(error) || error.response?.status !== 403) return false;
  const data = error.response.data as { detail?: unknown } | undefined;
  return typeof data?.detail === "string" && data.detail.toLowerCase().includes("banned");
}

function isAuthRejection(error: unknown): boolean {
  const status = axios.isAxiosError(error) ? error.response?.status : undefined;
  return status === 401 || status === 403;
}

async function requestNewTokens(): Promise<void> {
  const refreshToken = tokenStore?.getRefreshToken() ?? null;
  // Bare axios (not apiClient) so this call can never re-enter the interceptors.
  const { data } = await axios.post<unknown>(
    REFRESH_URL,
    refreshToken ? { refresh_token: refreshToken } : {},
    { baseURL: apiClient.defaults.baseURL, withCredentials: true, timeout: REQUEST_TIMEOUT_MS },
  );
  const tokens = refreshResponseSchema.parse(data);
  await tokenStore?.save({
    accessToken: tokens.access_token,
    refreshToken: tokens.refresh_token ?? null,
  });
}

// One refresh at a time; concurrent 401s all wait on the same request.
function refreshOnce(): Promise<void> {
  refreshInFlight ??= requestNewTokens().finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}

/**
 * Restores a session from the refresh token (HttpOnly cookie on web, stored token on native).
 * Resolves `false` for guests and on any failure, without emitting a session-expired event.
 */
export async function restoreSessionFromRefreshToken(): Promise<boolean> {
  try {
    await refreshOnce();
    return true;
  } catch {
    return false;
  }
}

function attachRequestHeaders(config: InternalAxiosRequestConfig): InternalAxiosRequestConfig {
  const token = tokenStore?.getAccessToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  // The backend localizes reference data (city names) by this header.
  const language = getLanguage?.();
  if (language) config.headers["Accept-Language"] = language;
  return config;
}

type RetriableConfig = InternalAxiosRequestConfig & { _retry?: boolean };

function getRetriableConfig(error: unknown): RetriableConfig | null {
  if (!axios.isAxiosError(error) || error.response?.status !== 401) return null;
  // Axios types `error.config` loosely; `_retry` is our own marker on that same object.
  const config = error.config as RetriableConfig | undefined;
  if (!config || config._retry || config.url?.startsWith(AUTH_URL_PREFIX)) return null;
  return config;
}

async function notifyAccountBanned(): Promise<void> {
  await tokenStore?.clear();
  accountBannedListeners.forEach((listener) => listener());
}

function isActiveSessionBanError(error: unknown): boolean {
  return (
    isAccountBannedResponse(error) &&
    axios.isAxiosError(error) &&
    !error.config?.url?.startsWith(AUTH_URL_PREFIX) &&
    Boolean(tokenStore?.getAccessToken())
  );
}

async function handleRefreshFailure(refreshError: unknown): Promise<void> {
  if (isAccountBannedResponse(refreshError)) {
    await notifyAccountBanned();
    return;
  }
  if (isAuthRejection(refreshError)) {
    // Only an explicit rejection ends the session; offline or 5xx must not log the user out.
    await tokenStore?.clear();
    sessionExpiredListeners.forEach((listener) => listener());
  }
}

async function retryAfterRefresh(error: unknown): Promise<unknown> {
  if (isActiveSessionBanError(error)) {
    await notifyAccountBanned();
    throw error;
  }

  const config = getRetriableConfig(error);
  if (!config) throw error;

  config._retry = true;
  try {
    await refreshOnce();
  } catch (refreshError) {
    await handleRefreshFailure(refreshError);
    throw error;
  }
  return apiClient(config);
}

/** Called from `bootstrap()`; calling it again replaces the interceptors instead of stacking them. */
export function configureApiClient(options: {
  baseURL: string;
  tokenStore: TokenStore;
  getLanguage: () => string;
}): void {
  apiClient.defaults.baseURL = options.baseURL;
  tokenStore = options.tokenStore;
  getLanguage = options.getLanguage;
  if (interceptorIds) {
    apiClient.interceptors.request.eject(interceptorIds.request);
    apiClient.interceptors.response.eject(interceptorIds.response);
  }
  interceptorIds = {
    request: apiClient.interceptors.request.use(attachRequestHeaders),
    response: apiClient.interceptors.response.use(undefined, retryAfterRefresh),
  };
}
