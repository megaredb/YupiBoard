import { PushNotifications, type Token } from "@capacitor/push-notifications";
import { z } from "zod";
import { isNativePlatform } from "@/shared/platform/is-native";

// Android adds its own keys (some null) next to the backend's; only ours are read.
const pushDataSchema = z.object({
  notification_id: z.string().optional().catch(undefined),
  notification_type: z.string().optional().catch(undefined),
  event_id: z.string().optional().catch(undefined),
});

type PushData = z.infer<typeof pushDataSchema>;

/** The Android notification channel every push goes to. The backend sends the same id. */
const PUSH_CHANNEL_ID = "yupiboard_notifications";

let registeredToken: string | null = null;

/**
 * Creates the app's notification channel, which users see (and can mute) in Android settings.
 * Calling it again only updates the name and description, e.g. after a language switch: the
 * importance is fixed once the channel exists.
 */
export async function ensurePushChannel(name: string, description: string): Promise<void> {
  if (!isNativePlatform()) return;
  await PushNotifications.createChannel({
    id: PUSH_CHANNEL_ID,
    name,
    description,
    importance: 4, // High: shows a heads-up banner.
    // No `visibility`: the lock screen then follows the user's system setting, like other apps.
  });
}

/**
 * No timeout: on a fresh install the first token can take long (more so without Google Play
 * services), and giving up early would drop it. Firebase reports failure as `registrationError`.
 */
async function registerForToken(): Promise<string | null> {
  let finish: (token: string | null) => void = () => {};
  const token = new Promise<string | null>((resolve) => {
    finish = resolve;
  });
  const handles = await Promise.all([
    PushNotifications.addListener("registration", (result: Token) => finish(result.value)),
    PushNotifications.addListener("registrationError", () => finish(null)),
  ]);
  try {
    await PushNotifications.register();
    return await token;
  } finally {
    for (const handle of handles) void handle.remove();
  }
}

async function hasPushPermission(): Promise<boolean> {
  const current = await PushNotifications.checkPermissions();
  if (current.receive === "granted") return true;
  if (current.receive === "denied") return false;
  const requested = await PushNotifications.requestPermissions();
  return requested.receive === "granted";
}

/**
 * This install's push token, asking for the notification permission once. `null` on web, when
 * the user declines, or when Firebase cannot issue a token.
 */
export async function requestPushToken(): Promise<string | null> {
  if (!isNativePlatform() || !(await hasPushPermission())) return null;
  const token = await registerForToken();
  if (token) registeredToken = token;
  return token;
}

/** The token from the last successful `requestPushToken()`, for unregistering on logout. */
export function getPushToken(): string | null {
  return registeredToken;
}

/** The user tapped a push notification; the handler gets its data payload. */
export function onPushNotificationOpened(handler: (data: PushData) => void): () => void {
  if (!isNativePlatform()) return () => {};
  const listener = PushNotifications.addListener("pushNotificationActionPerformed", (action) => {
    const payload: unknown = action.notification.data;
    const parsed = pushDataSchema.safeParse(payload);
    handler(parsed.success ? parsed.data : {});
  });
  return () => void listener.then((handle) => handle.remove());
}
