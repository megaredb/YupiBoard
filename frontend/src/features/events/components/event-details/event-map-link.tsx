import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { ExternalLink } from "@/shared/components/external-link";
import { getEventMapUrl } from "@/features/events/lib/get-event-map-url";

interface EventMapLinkProps {
  event: Pick<EventRead, "address" | "city">;
  className?: string;
  children: ReactNode;
}

export function EventMapLink({ event, className, children }: EventMapLinkProps) {
  const { t } = useTranslation();

  return (
    <ExternalLink href={getEventMapUrl(event)} className={className}>
      {children}
      <span className="sr-only">{t("events.details.opensMap")}</span>
    </ExternalLink>
  );
}
