import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import type { CapacitorConfig } from "@capacitor/cli";

const DEFAULT_HOSTNAME = "yupiboard.localhost";

function readHostnameFromUrl(raw: string | undefined): string | null {
  if (!raw) return null;
  try {
    return new URL(raw).hostname || null;
  } catch {
    return null;
  }
}

function readPublicWebUrlFromRootEnv(): string | undefined {
  const envPath = path.resolve(import.meta.dirname, "..", ".env");
  if (!existsSync(envPath)) return undefined;
  const match = readFileSync(envPath, "utf8").match(/^VITE_PUBLIC_WEB_URL=(.+)$/m);
  return match?.[1]?.trim().replace(/^["']|["']$/g, "");
}

function resolveHostname(): string {
  const explicit = process.env.CAPACITOR_HOSTNAME?.trim();
  if (explicit) return explicit;
  return (
    readHostnameFromUrl(process.env.VITE_PUBLIC_WEB_URL) ??
    readHostnameFromUrl(readPublicWebUrlFromRootEnv()) ??
    DEFAULT_HOSTNAME
  );
}

const config: CapacitorConfig = {
  appId: "com.yupiboard.app",
  appName: "YupiBoard",
  webDir: "dist",
  server: {
    androidScheme: "https",
    hostname: resolveHostname(),
  },
  plugins: {
    Preferences: {
      group: "YupiBoardPreferences",
    },
    // No "alert": Android shows no banner while the app is open, where the notification bell
    // already updates over SSE.
    PushNotifications: { presentationOptions: [] },
    SocialLogin: {
      providers: { google: true, facebook: false, apple: false, twitter: false },
    },
  },
};

export default config;
