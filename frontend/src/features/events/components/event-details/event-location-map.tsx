import { ArrowUpRight } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { cn } from "@/shared/lib/cn";
import { buttonVariants } from "@/shared/ui/button-variants";
import { Card } from "@/shared/ui/card";
import { EventMapLink } from "@/features/events/components/event-details/event-map-link";
import { EventMapPreview } from "@/features/events/components/event-details/event-map-preview";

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

        <EventMapPreview event={event} />
      </Card.Content>
    </Card>
  );
}
