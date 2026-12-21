import type { ReactNode } from "react";
import type { EventRead } from "@/shared/api/generated/model";
import { ReportEventButton } from "@/features/events/components/event-details/report-event-button";
import { MobileTopBar } from "@/features/events/components/mobile-top-bar";
import { useGoBack } from "@/features/events/hooks/use-go-back";

interface MobileEventTopBarProps {
  event: EventRead;
  isHost: boolean;
  isModerating: boolean;
  /** Share and favorite buttons, shown after the report button. */
  children: ReactNode;
}

export function MobileEventTopBar({
  event,
  isHost,
  isModerating,
  children,
}: MobileEventTopBarProps) {
  const goBack = useGoBack();

  return (
    <MobileTopBar
      onBack={goBack}
      actions={
        <div className="flex items-center gap-2">
          <ReportEventButton
            event={event}
            isHost={isHost}
            isModerating={isModerating}
            placement="bar"
          />
          {children}
        </div>
      }
    />
  );
}
