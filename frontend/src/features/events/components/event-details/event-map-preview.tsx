import { MapPin } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { ExternalLink } from "@/shared/components/external-link";
import { cn } from "@/shared/lib/cn";
import { EventMapLink } from "@/features/events/components/event-details/event-map-link";
import { getMapTiles } from "@/features/events/lib/get-map-tiles";

const OSM_COPYRIGHT_URL = "https://www.openstreetmap.org/copyright";

interface EventMapPreviewProps {
  event: Pick<EventRead, "lat" | "lon" | "address" | "city">;
}

/** A still map made of a few image tiles: much lighter than an embedded interactive map. */
export function EventMapPreview({ event }: EventMapPreviewProps) {
  const { t } = useTranslation();

  return (
    <div className="relative isolate h-48 w-full overflow-hidden rounded-xl border border-border/60 bg-muted/40 sm:h-56">
      {/* The tiles have no dark theme of their own; the filter darkens them and keeps the hues. */}
      <div className="absolute inset-0 dark:hue-rotate-180 dark:invert">
        {getMapTiles(event.lat, event.lon).map((tile) => (
          <img
            key={tile.url}
            src={tile.url}
            alt=""
            width={256}
            height={256}
            loading="lazy"
            draggable={false}
            className={cn(
              "absolute top-1/2 left-1/2 size-64 max-w-none",
              tile.isOuter && "max-sm:hidden",
            )}
            style={{ translate: `${tile.offsetX}px ${tile.offsetY}px` }}
          />
        ))}
      </div>
      <MapPin
        aria-hidden
        className="absolute top-1/2 left-1/2 size-9 -translate-x-1/2 -translate-y-full fill-primary text-primary-foreground drop-shadow-md"
      />
      <EventMapLink event={event} className="absolute inset-0">
        <span className="sr-only">{t("events.details.mapLabel", { place: event.address })}</span>
      </EventMapLink>
      <div className="pointer-events-none absolute top-2.5 left-1/2 max-w-[calc(100%-2rem)] -translate-x-1/2 truncate rounded-lg bg-card/95 px-3 py-1 text-xs font-medium text-foreground shadow-sm ring-1 ring-border/70">
        {event.address}
      </div>
      <ExternalLink
        href={OSM_COPYRIGHT_URL}
        className="absolute right-0 bottom-0 rounded-tl-lg bg-card/90 px-2 py-0.5 text-xs text-muted-foreground hover:underline"
      >
        {t("events.details.mapAttribution")}
      </ExternalLink>
    </div>
  );
}
