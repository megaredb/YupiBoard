import { App } from "@capacitor/app";
import { isNativePlatform } from "@/shared/platform/is-native";

function toInAppHref(url: string): string {
  const parsed = new URL(url);
  return `${parsed.pathname}${parsed.search}`;
}

/**
 * Android App Links: hands the in-app path (`/verify-email?token=…`) to the router.
 * `appUrlOpen` only fires while the app is running, so a link that cold-starts the app is read
 * from the launch intent instead.
 */
export function onDeepLink(handler: (href: string) => void): () => void {
  if (!isNativePlatform()) return () => {};
  void App.getLaunchUrl().then((launch) => {
    if (launch?.url) handler(toInAppHref(launch.url));
  });
  const listener = App.addListener("appUrlOpen", ({ url }) => handler(toInAppHref(url)));
  return () => void listener.then((handle) => handle.remove());
}
