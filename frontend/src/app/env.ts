import { z } from "zod";
import { isNativePlatform } from "@/shared/platform/is-native";
import { getWebOrigin, readRuntimeEnv } from "@/shared/platform/runtime-env";

const rawEnvSchema = z.object({
  VITE_API_BASE_URL: z.string().optional(),
  VITE_ANDROID_API_BASE_URL: z.string().optional(),
  VITE_PUBLIC_WEB_URL: z.string().optional(),
  VITE_GOOGLE_CLIENT_ID: z.string().optional(),
});

const envSchema = z.object({
  VITE_API_BASE_URL: z.url(),
  // Optional: the backend origin as seen from the Android app. A device cannot forward its port
  // 443 to the dev machine, so local testing goes through another port (see `pnpm cap:run`).
  VITE_ANDROID_API_BASE_URL: z.url().optional(),
  VITE_PUBLIC_WEB_URL: z.url(),
  // Optional so the app runs without Google sign-in configured; the button then reports it.
  VITE_GOOGLE_CLIENT_ID: z.string().optional(),
});

export interface Env {
  apiBaseUrl: string;
  publicWebUrl: string;
  googleClientId: string | null;
}

function firstNonEmpty(...values: (string | undefined)[]): string | undefined {
  for (const value of values) {
    const trimmed = value?.trim();
    if (trimmed) return trimmed;
  }
  return undefined;
}

/** The only reader of `import.meta.env` (SEC-1). Throws on missing or malformed values. */
export function readEnv(): Env {
  const build = rawEnvSchema.parse(import.meta.env);
  const native = isNativePlatform();
  const runtime = native ? {} : readRuntimeEnv();
  const origin = native ? undefined : getWebOrigin();

  const merged = {
    VITE_API_BASE_URL: firstNonEmpty(runtime.VITE_API_BASE_URL, build.VITE_API_BASE_URL, origin),
    VITE_ANDROID_API_BASE_URL: firstNonEmpty(build.VITE_ANDROID_API_BASE_URL),
    VITE_PUBLIC_WEB_URL: firstNonEmpty(
      runtime.VITE_PUBLIC_WEB_URL,
      build.VITE_PUBLIC_WEB_URL,
      origin,
    ),
    VITE_GOOGLE_CLIENT_ID: firstNonEmpty(
      runtime.VITE_GOOGLE_CLIENT_ID,
      build.VITE_GOOGLE_CLIENT_ID,
    ),
  };

  const parsed = envSchema.safeParse(merged);
  if (!parsed.success) {
    throw new Error(`Invalid environment variables:\n${z.prettifyError(parsed.error)}`);
  }
  const { VITE_API_BASE_URL, VITE_ANDROID_API_BASE_URL } = parsed.data;
  return {
    apiBaseUrl: native && VITE_ANDROID_API_BASE_URL ? VITE_ANDROID_API_BASE_URL : VITE_API_BASE_URL,
    publicWebUrl: parsed.data.VITE_PUBLIC_WEB_URL,
    googleClientId: parsed.data.VITE_GOOGLE_CLIENT_ID || null,
  };
}
