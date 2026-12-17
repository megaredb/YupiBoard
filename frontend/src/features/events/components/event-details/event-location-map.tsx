import { ArrowUpRight } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { openExternalUrl } from "@/shared/platform/external-link";
import { Card } from "@/shared/ui/card";
import { getEventMapUrl, getEventOsmEmbedUrl } from "@/features/events/lib/get-event-map-url";

interface EventLocationMapProps {
  event: Pick<EventRead, "lat" | "lon" | "address" | "city">;
}

export function EventLocationMap({ event }: EventLocationMapProps) {
  const { t } = useTranslation();

  if (!Number.isFinite(event.lat) || !Number.isFinite(event.lon)) return null;

  const embedUrl = getEventOsmEmbedUrl(event.lat, event.lon);
  const googleMapsUrl = getEventMapUrl(event);
  const venueLabel = event.address;

  return (
    <Card size="lg">
      <Card.Content className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-foreground">
            {t("events.details.locationTitle")}
          </h2>
          <button
            type="button"
            onClick={() => openExternalUrl(googleMapsUrl)}
            className="inline-flex cursor-pointer items-center gap-1 text-xs font-medium text-primary hover:underline"
          >
            <span>{t("events.details.openInGoogleMaps")}</span>
            <ArrowUpRight aria-hidden className="size-3.5" />
          </button>
        </div>

        <div className="relative h-48 w-full overflow-hidden rounded-xl border border-border/60 bg-muted/40 sm:h-56">
          <iframe
            src={embedUrl}
            title={t("events.details.mapFrameTitle", { place: venueLabel })}
            loading="lazy"
            referrerPolicy="no-referrer-when-downgrade"
            className="size-full border-0"
          />
          {venueLabel && (
            <div className="pointer-events-none absolute top-2.5 left-1/2 max-w-[calc(100%-2rem)] -translate-x-1/2 truncate rounded-lg bg-card/95 px-3 py-1 text-xs font-medium text-foreground shadow-sm ring-1 ring-border/70">
              {venueLabel}
            </div>
          )}
        </div>
      </Card.Content>
    </Card>
  );
}
