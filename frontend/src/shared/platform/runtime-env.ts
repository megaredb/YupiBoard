interface RuntimeEnv {
  VITE_API_BASE_URL?: string;
  VITE_PUBLIC_WEB_URL?: string;
  VITE_GOOGLE_CLIENT_ID?: string;
}

declare global {
  interface Window {
    __YUPIBOARD_ENV__?: RuntimeEnv;
  }
}

/** Returns runtime web env injected by the Docker nginx entrypoint, or an empty object. */
export function readRuntimeEnv(): RuntimeEnv {
  if (typeof window === "undefined") return {};
  return window.__YUPIBOARD_ENV__ ?? {};
}

/** Current browser origin for single-subdomain web deployments when build-time URLs are unset. */
export function getWebOrigin(): string | undefined {
  if (typeof window === "undefined") return undefined;
  const origin = window.location.origin;
  return origin && origin !== "null" ? origin : undefined;
}
