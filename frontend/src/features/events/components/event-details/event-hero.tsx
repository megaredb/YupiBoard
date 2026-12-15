import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { formatShortDateTime } from "@/shared/lib/format/format-date";

interface EventHeroProps {
  photoUrl: string | null;
  isPromoted: boolean;
  /** Only the organizer and admins receive the end of the promotion. */
  promotedUntil: string | null | undefined;
  actions: ReactNode;
}

export function EventHero({ photoUrl, isPromoted, promotedUntil, actions }: EventHeroProps) {
  const { t } = useTranslation();
  const promotedLabel = promotedUntil
    ? t("events.promotedUntil", { date: formatShortDateTime(promotedUntil) })
    : t("events.promoted");

  return (
    <div className="relative aspect-video w-full overflow-hidden bg-linear-to-br from-primary/20 via-primary/10 to-muted desktop:rounded-2xl 2xl:aspect-21/9">
      {photoUrl && (
        <img src={photoUrl} alt="" width={1600} height={900} className="size-full object-cover" />
      )}
      {isPromoted && (
        <span className="absolute bottom-3 left-3 rounded-full bg-card/95 px-3.5 py-1 text-xs font-semibold text-foreground shadow-sm backdrop-blur-xs desktop:top-4 desktop:bottom-auto desktop:left-4">
          {promotedLabel}
        </span>
      )}
      <div className="absolute top-4 right-4 hidden desktop:block">{actions}</div>
    </div>
  );
}
