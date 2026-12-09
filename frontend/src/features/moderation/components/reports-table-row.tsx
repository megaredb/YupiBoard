import { Link } from "@tanstack/react-router";
import { ArrowUpRight, Calendar, User } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ComplaintRead, ComplaintStatus } from "@/shared/api/generated/model";
import type { TranslationKey } from "@/shared/i18n/translation-key";
import { cn } from "@/shared/lib/cn";

export interface ReportRowProps {
  complaint: ComplaintRead;
  reporterName: string;
  organizerName: string;
  strikesCount: number;
  isResolving: boolean;
  onConfirmClick: () => void;
  onRejectClick: () => void;
}

const STATUS_BADGE_CLASSES: Record<ComplaintStatus, string> = {
  Pending: "bg-amber-500/15 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300",
  Violation_Confirmed:
    "bg-emerald-500/15 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300",
  Rejected: "bg-muted text-muted-foreground",
};

const STATUS_LABEL_KEYS: Record<ComplaintStatus, TranslationKey> = {
  Pending: "moderation.reports.status.pending",
  Violation_Confirmed: "moderation.reports.status.violationConfirmed",
  Rejected: "moderation.reports.status.rejected",
};

function formatShortDate(iso: string, locale: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat(locale, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}

function OrganizerLinks({
  complaint,
  organizerName,
}: {
  complaint: ComplaintRead;
  organizerName: string;
}) {
  const { t } = useTranslation();

  return (
    <div className="flex flex-col gap-0.5">
      <Link
        to="/users/$userId"
        params={{ userId: complaint.target_user_id }}
        className="text-sm font-medium text-primary hover:underline"
      >
        {organizerName}
      </Link>
      {complaint.target_entity === "Event" && (
        <Link
          to="/events/$eventId"
          params={{ eventId: complaint.target_id }}
          className="inline-flex items-center gap-1 text-xs text-primary/80 hover:text-primary"
        >
          <span>{t("moderation.reports.viewEventPage")}</span>
          <ArrowUpRight aria-hidden className="size-3 shrink-0" />
        </Link>
      )}
    </div>
  );
}

function ReportActions({
  complaint,
  isResolving,
  onConfirmClick,
  onRejectClick,
}: {
  complaint: ComplaintRead;
  isResolving: boolean;
  onConfirmClick: () => void;
  onRejectClick: () => void;
}) {
  const { t, i18n } = useTranslation();

  if (complaint.status !== "Pending") {
    const label = complaint.resolved_at
      ? t("moderation.reports.reviewedOn", {
          date: formatShortDate(complaint.resolved_at, i18n.language),
        })
      : t("moderation.reports.reviewed");
    return <span className="text-xs text-muted-foreground">{label}</span>;
  }

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <button
        type="button"
        disabled={isResolving}
        onClick={onConfirmClick}
        className="cursor-pointer rounded-lg bg-red-500 px-2.5 py-1.5 text-xs font-medium whitespace-nowrap text-white transition-colors hover:bg-red-600 disabled:pointer-events-none disabled:opacity-50"
      >
        {t("moderation.reports.confirmViolation")}
      </button>
      <button
        type="button"
        disabled={isResolving}
        onClick={onRejectClick}
        className="cursor-pointer rounded-lg border border-border bg-card px-2.5 py-1.5 text-xs font-medium whitespace-nowrap text-foreground transition-colors hover:bg-muted disabled:pointer-events-none disabled:opacity-50"
      >
        {t("moderation.reports.reject")}
      </button>
    </div>
  );
}

export function ReportsTableRow({
  complaint,
  reporterName,
  organizerName,
  strikesCount,
  isResolving,
  onConfirmClick,
  onRejectClick,
}: ReportRowProps) {
  const { t, i18n } = useTranslation();

  return (
    <tr className="border-t border-border/70 align-middle">
      <td className="px-3 py-3.5 text-sm font-medium text-foreground">{reporterName}</td>
      <td className="px-3 py-3.5">
        <OrganizerLinks complaint={complaint} organizerName={organizerName} />
      </td>
      <td className="px-3 py-3.5 whitespace-nowrap">
        <span
          className={cn(
            "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium",
            strikesCount >= 2
              ? "bg-amber-500/15 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300"
              : "bg-muted text-muted-foreground",
          )}
        >
          {t("moderation.reports.strikesBadge", { count: strikesCount })}
        </span>
      </td>
      <td className="px-3 py-3.5 text-sm text-foreground">{complaint.reason}</td>
      <td className="px-3 py-3.5 text-xs whitespace-nowrap text-muted-foreground">
        {formatShortDate(complaint.created_at, i18n.language)}
      </td>
      <td className="px-3 py-3.5 whitespace-nowrap">
        <span
          className={cn(
            "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium",
            STATUS_BADGE_CLASSES[complaint.status],
          )}
        >
          {t(STATUS_LABEL_KEYS[complaint.status])}
        </span>
      </td>
      <td className="px-3 py-3.5">
        <ReportActions
          complaint={complaint}
          isResolving={isResolving}
          onConfirmClick={onConfirmClick}
          onRejectClick={onRejectClick}
        />
      </td>
    </tr>
  );
}

export function ReportsMobileCard({
  complaint,
  reporterName,
  organizerName,
  strikesCount,
  isResolving,
  onConfirmClick,
  onRejectClick,
}: ReportRowProps) {
  const { t, i18n } = useTranslation();

  return (
    <li className="space-y-3 rounded-xl bg-card p-4 shadow-sm ring-1 ring-foreground/10">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <OrganizerLinks complaint={complaint} organizerName={organizerName} />
        <div className="flex flex-wrap items-center gap-1.5">
          <span
            className={cn(
              "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium",
              strikesCount >= 2
                ? "bg-amber-500/15 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300"
                : "bg-muted text-muted-foreground",
            )}
          >
            {t("moderation.reports.strikesBadge", { count: strikesCount })}
          </span>
          <span
            className={cn(
              "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium",
              STATUS_BADGE_CLASSES[complaint.status],
            )}
          >
            {t(STATUS_LABEL_KEYS[complaint.status])}
          </span>
        </div>
      </div>

      <p className="text-sm text-foreground">{complaint.reason}</p>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <User aria-hidden className="size-3.5" />
            {t("moderation.reports.reportedBy", { name: reporterName })}
          </span>
          <span className="inline-flex items-center gap-1">
            <Calendar aria-hidden className="size-3.5" />
            {formatShortDate(complaint.created_at, i18n.language)}
          </span>
        </div>
        <ReportActions
          complaint={complaint}
          isResolving={isResolving}
          onConfirmClick={onConfirmClick}
          onRejectClick={onRejectClick}
        />
      </div>
    </li>
  );
}
