import { Share } from "@capacitor/share";
import { isNativePlatform } from "@/shared/platform/is-native";

export interface ShareContent {
  title: string;
  /** The ready message that accompanies the link. */
  text: string;
  url: string;
}

export type ShareResult = "shared" | "copied" | "cancelled";

function isUserCancel(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

async function shareOnWeb(content: ShareContent): Promise<ShareResult> {
  if (typeof navigator.share === "function") {
    try {
      await navigator.share(content);
      return "shared";
    } catch (error) {
      if (isUserCancel(error)) return "cancelled";
      throw error;
    }
  }
  await navigator.clipboard.writeText(content.url);
  return "copied";
}

async function shareOnNative(content: ShareContent): Promise<ShareResult> {
  try {
    await Share.share(content);
    return "shared";
  } catch {
    // The plugin rejects when the user closes the share sheet.
    return "cancelled";
  }
}

/** Opens the system share sheet, or copies the link where sharing is unavailable. */
export function shareLink(content: ShareContent): Promise<ShareResult> {
  return isNativePlatform() ? shareOnNative(content) : shareOnWeb(content);
}
