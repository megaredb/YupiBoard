// Lets the Stripe CLI authenticate with the test key from .env instead of `stripe login`,
// whose session expires every 90 days and is per machine.
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { parseEnv } from "node:util";

export const WEBHOOK_URL = "localhost:8080/api/v1/promotions/webhook";
export const LISTEN_ARGS = ["listen", "--all-snapshot", "--forward-to", WEBHOOK_URL];

const isWindows = process.platform === "win32";

export function readStripeKey() {
  if (process.env.STRIPE_SECRET_KEY) return process.env.STRIPE_SECRET_KEY;
  if (!existsSync(".env")) return "";
  return parseEnv(readFileSync(".env", "utf8")).STRIPE_SECRET_KEY ?? "";
}

// The key goes through STRIPE_API_KEY, not --api-key, so it never shows in process listings.
export function stripeEnv(key, baseEnv = process.env) {
  return key ? { ...baseEnv, STRIPE_API_KEY: key } : baseEnv;
}

export function isStripeCliInstalled() {
  return spawnSync("stripe", ["version"], { shell: isWindows, stdio: "ignore" }).status === 0;
}

// The signing secret is tied to the key, so asking for it keeps the backend in step with the
// listener even when .env holds a stale STRIPE_WEBHOOK_SECRET.
export function fetchWebhookSecret(key) {
  const result = spawnSync("stripe", ["listen", "--print-secret"], {
    shell: isWindows,
    env: stripeEnv(key),
    encoding: "utf8",
  });
  const secret = result.stdout?.trim() ?? "";
  return result.status === 0 && secret.startsWith("whsec_") ? secret : "";
}
