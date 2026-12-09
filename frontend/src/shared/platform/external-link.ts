import { isNativePlatform } from "@/shared/platform/is-native";

/**
 * Opens a page outside the app. Web: a new tab. Android: navigating the WebView to another origin
 * makes Capacitor hand the URL to the system, which opens the browser or the matching app (Maps).
 */
export function openExternalUrl(url: string): void {
  if (isNativePlatform()) window.location.assign(url);
  else window.open(url, "_blank", "noopener,noreferrer");
}

/**
 * Leaves the app for a page that sends the user back here (a payment checkout). The same tab is
 * used on web too: a new tab opened after an async request is blocked as a popup by some browsers.
 */
export function goToExternalPage(url: string): void {
  window.location.assign(url);
}
