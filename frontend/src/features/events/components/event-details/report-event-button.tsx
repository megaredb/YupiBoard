import { useState } from "react";
import { Flag } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { RejectionReasonDialog } from "@/shared/components/rejection-reason-dialog";
import { cn } from "@/shared/lib/cn";
import { useReportEvent } from "@/features/events/hooks/use-report-event";
import { canReportEvent } from "@/features/events/lib/can-report-event";

interface ReportEventButtonProps {
  event: EventRead;
  isHost: boolean;
  isModerating: boolean;
  className?: string;
}

export function ReportEventButton({
  event,
  isHost,
  isModerating,
  className,
}: ReportEventButtonProps) {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  const { report, isPending } = useReportEvent(event.id);

  if (!canReportEvent(event, isHost, isModerating)) return null;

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
    <div className={cn("flex justify-center", className)}>
      <button
        type="button"
        disabled={isPending}
        onClick={handleOpen}
        className="inline-flex min-h-11 cursor-pointer items-center gap-1.5 px-2 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground disabled:pointer-events-none disabled:opacity-50"
      >
        <Flag className="size-3.5" aria-hidden="true" />
        <span>{t("events.report.button")}</span>
      </button>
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
