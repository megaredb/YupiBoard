import type { MouseEvent, ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { openExternalUrl } from "@/shared/platform/external-link";
import { getEventMapUrl } from "@/features/events/lib/get-event-map-url";

interface EventMapLinkProps {
  event: Pick<EventRead, "address" | "city">;
  className?: string;
  children: ReactNode;
}

export function EventMapLink({ event, className, children }: EventMapLinkProps) {
  const { t } = useTranslation();
  const url = getEventMapUrl(event);
  const handleOpenMap = (clickEvent: MouseEvent<HTMLAnchorElement>) => {
    clickEvent.preventDefault();
    openExternalUrl(url);
  };

  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      onClick={handleOpenMap}
      className={className}
    >
      {children}
      <span className="sr-only">{t("events.details.opensMap")}</span>
    </a>
  );
}
