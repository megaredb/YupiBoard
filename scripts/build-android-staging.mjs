#!/usr/bin/env node
// Builds an Android APK pointed at a single-subdomain VPS staging/production URL without
// editing your local `.env`.
//
// Usage:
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

const env = {
  ...process.env,
  VITE_API_BASE_URL: origin,
  VITE_ANDROID_API_BASE_URL: origin,
  VITE_PUBLIC_WEB_URL: origin,
  CAPACITOR_HOSTNAME: hostname,
  ...(googleClientId ? { GOOGLE_CLIENT_ID: googleClientId, VITE_GOOGLE_CLIENT_ID: googleClientId } : {}),
};

const frontendDir = path.resolve(import.meta.dirname, "..", "frontend");
const buildCmd = isRelease ? "cap:release" : "cap:build";

process.stdout.write(`Building Android APK (${isRelease ? "release" : "debug"}) for ${origin}...\n`);
const result = spawnSync("pnpm", ["--dir", frontendDir, "run", buildCmd], {
  env,
  stdio: "inherit",
});
process.exit(result.status ?? 1);
