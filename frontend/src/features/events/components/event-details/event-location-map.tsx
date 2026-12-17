import { ArrowUpRight } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { cn } from "@/shared/lib/cn";
import { buttonVariants } from "@/shared/ui/button-variants";
import { Card } from "@/shared/ui/card";
import { EventMapLink } from "@/features/events/components/event-details/event-map-link";
import { getEventOsmEmbedUrl } from "@/features/events/lib/get-event-map-url";

interface EventLocationMapProps {
  event: Pick<EventRead, "lat" | "lon" | "address" | "city">;
}

export function EventLocationMap({ event }: EventLocationMapProps) {
  const { t } = useTranslation();

  return (
    <Card size="lg">
      <Card.Content className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-foreground">
            {t("events.details.locationTitle")}
          </h2>
          <EventMapLink
            event={event}
            className={cn(buttonVariants({ variant: "link", size: "sm" }), "px-0")}
          >
            {t("events.details.openInGoogleMaps")}
            <ArrowUpRight aria-hidden />
          </EventMapLink>
        </div>

        <div className="relative h-48 w-full overflow-hidden rounded-xl border border-border/60 bg-muted/40 sm:h-56">
          {/* The embed has no dark theme of its own; the filter darkens it and keeps the hues. */}
          <iframe
            src={getEventOsmEmbedUrl(event.lat, event.lon)}
            title={t("events.details.mapFrameTitle", { place: event.address })}
            loading="lazy"
            referrerPolicy="no-referrer-when-downgrade"
            className="size-full border-0 dark:hue-rotate-180 dark:invert"
          />
          {/* On touch screens the embed would capture swipes and block page scrolling, so a tap
              opens the maps app instead. */}
          <EventMapLink event={event} className="absolute inset-0 hidden pointer-coarse:block">
            <span className="sr-only">{t("events.details.openInGoogleMaps")}</span>
          </EventMapLink>
          <div className="pointer-events-none absolute top-2.5 left-1/2 max-w-[calc(100%-2rem)] -translate-x-1/2 truncate rounded-lg bg-card/95 px-3 py-1 text-xs font-medium text-foreground shadow-sm ring-1 ring-border/70">
            {event.address}
          </div>
        </div>
      </Card.Content>
    </Card>
  );
}
