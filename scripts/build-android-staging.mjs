#!/usr/bin/env node
// Builds an Android APK pointed at a deployed single-subdomain site without editing your local
// `.env`: the variables set here win over it for this build only.
//
// Usage:
//   pnpm android:build:prod
//   pnpm android:build:staging https://yupiboard.example.com [--release] [--google-client-id=...]
import { spawnSync } from "node:child_process";
import path from "node:path";

const args = process.argv.slice(2);
const rawUrl = args.find((arg) => !arg.startsWith("--"));
const isRelease = args.includes("--release");
const clientIdFlag = args.find((arg) => arg.startsWith("--google-client-id="));

if (!rawUrl || args.includes("--help") || args.includes("-h")) {
  process.stderr.write(
    "Usage: pnpm android:build:staging <https://subdomain.example.com> [--release] [--google-client-id=<id>]\n",
  );
  process.exit(rawUrl ? 0 : 1);
}

let parsedUrl;
try {
  parsedUrl = new URL(rawUrl);
} catch {
  process.stderr.write(`Invalid URL: ${rawUrl}\n`);
  process.exit(1);
}

const origin = parsedUrl.origin;
const hostname = parsedUrl.hostname;
const googleClientId =
  clientIdFlag?.slice("--google-client-id=".length) ??
  process.env.GOOGLE_CLIENT_ID ??
  process.env.VITE_GOOGLE_CLIENT_ID ??
  "";

// The committed debug key: its fingerprint is the one registered for Google sign-in and served in
// the site's assetlinks.json. android/keystore.properties or ANDROID_KEYSTORE_* override it.
const testSigning = {
  ANDROID_KEYSTORE_FILE: "app/debug.keystore",
  ANDROID_KEYSTORE_PASSWORD: "android",
  ANDROID_KEY_ALIAS: "androiddebugkey",
  ANDROID_KEY_PASSWORD: "android",
};

const env = {
  ...(isRelease && !process.env.ANDROID_KEYSTORE_FILE ? { ...process.env, ...testSigning } : process.env),
  VITE_API_BASE_URL: origin,
  VITE_ANDROID_API_BASE_URL: origin,
  VITE_PUBLIC_WEB_URL: origin,
  CAPACITOR_HOSTNAME: hostname,
  ...(googleClientId ? { GOOGLE_CLIENT_ID: googleClientId, VITE_GOOGLE_CLIENT_ID: googleClientId } : {}),
};

const frontendDir = path.resolve(import.meta.dirname, "..", "frontend");
// Release builds do not trust the mkcert CA, so they skip `cap:sync`, which requires it.
const commands = isRelease
  ? ["pnpm build", "pnpm exec cap sync android", "node tooling/build-android.mjs --release"]
  : ["pnpm cap:build"];

process.stdout.write(`Building Android APK (${isRelease ? "release" : "debug"}) for ${origin}...\n`);
for (const command of commands) {
  // A shell is needed to start pnpm on Windows, where it is a .cmd file.
  const { status } = spawnSync(command, { cwd: frontendDir, env, stdio: "inherit", shell: true });
  if (status !== 0) process.exit(status ?? 1);
}
