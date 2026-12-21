import { useState } from "react";
import { Flag } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { RejectionReasonDialog } from "@/shared/components/rejection-reason-dialog";
import { Button } from "@/shared/ui/button";
import { useReportEvent } from "@/features/events/hooks/use-report-event";
import { canReportEvent } from "@/features/events/lib/can-report-event";

interface ReportEventButtonProps {
  event: EventRead;
  isHost: boolean;
  isModerating: boolean;
  /** `inline` is a text button, `bar` an icon in the phone top bar. */
  placement: "inline" | "bar";
}

export function ReportEventButton({
  event,
  isHost,
  isModerating,
  placement,
}: ReportEventButtonProps) {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  const { report, isPending } = useReportEvent(event.id);

  if (!canReportEvent(event, isHost, isModerating)) return null;

  const isInBar = placement === "bar";
  const handleOpen = () => setIsOpen(true);
  const handleClose = () => setIsOpen(false);

  const options = [
    { id: "inappropriateContent", label: t("events.report.reasons.inappropriateContent") },
    { id: "fakeOrSpam", label: t("events.report.reasons.fakeOrSpam") },
    { id: "inaccurateDetails", label: t("events.report.reasons.inaccurateDetails") },
    { id: "missingDetails", label: t("events.report.reasons.missingDetails") },
    { id: "guidelinesViolation", label: t("events.report.reasons.guidelinesViolation") },
  ] as const;

  return (
    <div className="flex justify-center">
      <Button
        type="button"
        variant="ghost"
        size={isInBar ? "icon-lg" : "lg"}
        disabled={isPending}
        aria-label={t("events.report.button")}
        onClick={handleOpen}
        className={isInBar ? "rounded-full" : "text-muted-foreground"}
      >
        <Flag aria-hidden className={isInBar ? "size-5" : "size-4"} />
        {!isInBar && t("events.report.button")}
      </Button>
      {isOpen && (
        <RejectionReasonDialog
          copy={{
            title: t("events.report.dialog.title", { title: event.title }),
            description: t("events.report.dialog.description", { title: event.title }),
            reasonsLabel: t("events.report.dialog.reasonsLabel"),
            otherLabel: t("events.report.reasons.other"),
            otherPlaceholder: t("events.report.dialog.otherPlaceholder"),
            confirmLabel: t("events.report.dialog.confirm"),
            cancelLabel: t("common.cancel"),
          }}
          options={options}
          onConfirm={report}
          onClose={handleClose}
        />
      )}
    </div>
  );
}
