// Forwards Stripe test-mode webhooks to the local backend. Uses STRIPE_SECRET_KEY from .env when
// it is set, so no `stripe login` is needed; without it the CLI falls back to its login session.
import { spawn } from "node:child_process";

import { LISTEN_ARGS, readStripeKey, stripeEnv } from "./stripe.mjs";

const child = spawn("stripe", LISTEN_ARGS, {
  shell: process.platform === "win32",
  env: stripeEnv(readStripeKey()),
  stdio: "inherit",
});
child.on("exit", (code) => process.exit(code ?? 0));
