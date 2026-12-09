// Starts everything the app needs for a full local run, in the right order:
//   Docker (Postgres, Redis, Traefik, Mailpit) -> migrations -> API client -> backend, worker,
//   scheduler, Stripe webhook listener and Vite dev server. The worker and scheduler produce the
//   notifications and event reminders the UI shows, so they are part of the default set.
//
// Usage: pnpm dev:all [--skip-api] [--no-web] [--android]
//   --skip-api  do not regenerate the OpenAPI schema and the frontend client
//   --no-web    backend services only (`pnpm dev:be` = --no-web --skip-api)
//   --android   once the backend answers, build and run the app on connected phones/emulators
// The Stripe listener starts when STRIPE_SECRET_KEY is set and the Stripe CLI is installed.
// Ctrl+C stops every process this script started (Docker keeps running; `pnpm docker:down` stops it).
import { spawn, spawnSync } from "node:child_process";

import {
  fetchWebhookSecret,
  isStripeCliInstalled,
  LISTEN_ARGS,
  readStripeKey,
  stripeEnv,
} from "./stripe.mjs";

const BACKEND_URL = "http://localhost:8080/docs";
const BACKEND_WAIT_MS = 120_000;
const args = new Set(process.argv.slice(2));
const isWindows = process.platform === "win32";
const env = { ...process.env, PYTHONIOENCODING: "utf-8", PYTHONUTF8: "1" };
const children = [];

function runStep(title, command, commandArgs) {
  console.log(`\n==> ${title}`);
  const result = spawnSync(command, commandArgs, {
    stdio: "inherit",
    shell: isWindows,
    env,
  });
  if (result.status !== 0) {
    console.error(
      `\n"${title}" failed (exit code ${result.status}). Fix it and run again.`,
    );
    process.exit(result.status ?? 1);
  }
}

function prefixLines(label, stream, target) {
  let buffer = "";
  stream.on("data", (chunk) => {
    buffer += chunk.toString();
    const lines = buffer.split(/\r?\n/);
    buffer = lines.pop() ?? "";
    for (const line of lines) target.write(`[${label}] ${line}\n`);
  });
}

function startLongRunning(label, commandArgs, command = "pnpm", childEnv = env) {
  const child = spawn(command, commandArgs, {
    shell: isWindows,
    env: childEnv,
    stdio: ["ignore", "pipe", "pipe"],
  });
  prefixLines(label, child.stdout, process.stdout);
  prefixLines(label, child.stderr, process.stderr);
  child.on("exit", (code) => {
    if (!shuttingDown) console.error(`[${label}] exited with code ${code}`);
  });
  children.push(child);
  return child;
}

let shuttingDown = false;
function shutdown() {
  shuttingDown = true;
  for (const child of children) {
    if (child.pid === undefined) continue;
    if (isWindows)
      spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"], {
        stdio: "ignore",
      });
    else child.kill("SIGTERM");
  }
}

async function waitForBackend() {
  const deadline = Date.now() + BACKEND_WAIT_MS;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(BACKEND_URL);
      if (response.ok) return true;
    } catch {
      // Not listening yet.
    }
    await new Promise((resolve) => setTimeout(resolve, 1500));
  }
  return false;
}

process.on("SIGINT", () => {
  shutdown();
  process.exit(0);
});
process.on("SIGTERM", () => {
  shutdown();
  process.exit(0);
});

runStep(
  "Docker services",
  "docker",
  [
    "compose",
    "-f",
    "compose.yml",
    "-f",
    "compose.dev.yml",
    "up",
    "-d",
    "--wait",
  ],
  3,
);
runStep("Database migrations", "pnpm", ["migrate"]);
if (!args.has("--skip-api"))
  runStep("OpenAPI schema and API client", "pnpm", ["generate:api"]);

const stripeKey = readStripeKey();
const runStripe = stripeKey !== "" && isStripeCliInstalled();
if (runStripe) {
  console.log("\n==> Stripe webhook signing secret");
  const secret = fetchWebhookSecret(stripeKey);
  if (secret) env.STRIPE_WEBHOOK_SECRET = secret;
  else console.error("Stripe CLI gave no secret; using STRIPE_WEBHOOK_SECRET from .env.");
} else if (stripeKey !== "") {
  console.error("\nStripe CLI not found: payments start, but their webhooks won't reach the backend.");
}

console.log("\n==> Starting services (Ctrl+C stops them)\n");
startLongRunning("api", ["be", "dev"]);
startLongRunning("worker", ["be", "worker"]);
startLongRunning("scheduler", ["be", "scheduler"]);
if (runStripe) startLongRunning("stripe", LISTEN_ARGS, "stripe", stripeEnv(stripeKey, env));
if (!args.has("--no-web")) {
  startLongRunning("web", ["fe", "dev"]);
  console.log("Web:      https://yupiboard.localhost");
}
console.log("Swagger:  https://api.yupiboard.localhost/docs");
console.log("Mailpit:  see compose.dev.yml for the URL\n");

if (args.has("--android")) {
  if (await waitForBackend()) {
    runStep("Android app (cap:run)", "pnpm", ["fe", "cap:run"]);
    console.log(
      "\nAndroid app started. Run `pnpm fe cap:stop` before unplugging the phone.",
    );
  } else {
    console.error(
      `Backend did not answer at ${BACKEND_URL}; skipping the Android run.`,
    );
  }
}
