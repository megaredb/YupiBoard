import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { getRuntimeConfig } from "@/shared/config/runtime-config";
import { showToast } from "@/shared/lib/toast/toast-store";
import { shareLink } from "@/shared/platform/share";
import { isEventShareable } from "@/features/events/lib/is-event-shareable";

/**
 * Shares the public preview link: `/share/events/:id` serves the Open Graph tags that messengers
 * render as a card and then sends people on to the event page. The native app origin is not
 * shareable (PLAT-3), so the link is built from the public web URL.
 */
export function useShareEvent(event: Pick<EventRead, "id" | "title" | "status">): () => void {
  const { t } = useTranslation();

  return () => {
    if (!isEventShareable(event)) {
      showToast(t("events.details.shareUnavailable"), { tone: "error" });
      return;
    }
    const url = new URL(`/share/events/${event.id}`, getRuntimeConfig().publicWebUrl).toString();
    void shareLink({
      title: event.title,
      text: t("events.details.shareMessage", { title: event.title }),
      url,
    })
      .then((result) => {
        if (result === "copied") showToast(t("events.details.linkCopied"));
      })
      .catch(() => showToast(t("events.details.shareFailed"), { tone: "error" }));
  };
}
