import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { AdminAuditLogRead } from "@/shared/api/generated/model";
import { formatShortDateTime } from "@/shared/lib/format/format-date";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Card } from "@/shared/ui/card";
import { Skeleton } from "@/shared/ui/skeleton";
import { useAuditLogs } from "@/features/moderation/hooks/use-audit-logs";
import {
  getAuditActionLabel,
  getAuditReasonLabel,
  getAuditTargetLabel,
  type AuditLabel,
} from "@/features/moderation/lib/audit-log-labels";

function AuditLogRow({ log }: { log: AdminAuditLogRead }) {
  const { t } = useTranslation();
  const toText = (label: AuditLabel) => (label.kind === "key" ? t(label.key) : label.text);
  const reason = log.justification_reason
    ? toText(getAuditReasonLabel(log.justification_reason))
    : null;

  return (
    <div className="flex flex-col gap-1.5 rounded-lg border border-border p-3 text-sm sm:flex-row sm:items-center sm:justify-between sm:gap-3">
      <div className="min-w-0 space-y-0.5">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="muted">{toText(getAuditActionLabel(log.action_type))}</Badge>
          <span className="text-xs text-muted-foreground">
            {toText(getAuditTargetLabel(log.target_entity))}
          </span>
        </div>
        {reason && <p className="text-muted-foreground">{reason}</p>}
      </div>
      <span className="shrink-0 text-xs text-muted-foreground">
        {formatShortDateTime(log.executed_at)}
      </span>
    </div>
  );
}

interface AuditLogsListProps {
  isPending: boolean;
  isError: boolean;
  items: readonly AdminAuditLogRead[];
  onRetry: () => void;
}

function AuditLogsList({ isPending, isError, items, onRetry }: AuditLogsListProps) {
  const { t } = useTranslation();
  if (isError) {
    return (
      <div className="flex flex-wrap items-center gap-3 text-sm text-destructive">
        <span>{t("moderation.auditLogs.loadFailed")}</span>
        <Button type="button" variant="outline" size="sm" onClick={onRetry}>
          {t("common.retry")}
        </Button>
      </div>
    );
  }
  if (isPending) {
    return (
      <div className="space-y-2">
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
      </div>
    );
  }
  if (items.length === 0) {
    return <p className="text-sm text-muted-foreground">{t("moderation.auditLogs.empty")}</p>;
  }
  return (
    <div className="space-y-2">
      {items.map((log) => (
        <AuditLogRow key={log.id} log={log} />
      ))}
    </div>
  );
}

export function AuditLogsSection() {
  const { t } = useTranslation();
  const [page, setPage] = useState(1);
  const { data, isPending, isError, refetch } = useAuditLogs(page);
  const items = data?.items ?? [];
  const totalPages = data?.total_pages ?? 1;

  const handlePrev = () => setPage((p) => Math.max(1, p - 1));
  const handleNext = () => setPage((p) => Math.min(totalPages, p + 1));
  const handleRetry = () => void refetch();

  return (
    <Card size="lg">
      <Card.Header>
        <Card.Title size="lg">{t("moderation.auditLogs.title")}</Card.Title>
        <Card.Description>{t("moderation.auditLogs.description")}</Card.Description>
      </Card.Header>
      <Card.Content className="space-y-3">
        <AuditLogsList
          isPending={isPending}
          isError={isError}
          items={items}
          onRetry={handleRetry}
        />
        {totalPages > 1 && (
          <div className="flex items-center justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={handlePrev}
            >
              {t("common.pagination.previous")}
            </Button>
            <span className="text-xs text-muted-foreground">
              {t("moderation.auditLogs.pageIndicator", { page, total: totalPages })}
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={page >= totalPages}
              onClick={handleNext}
            >
              {t("common.pagination.next")}
            </Button>
          </div>
        )}
      </Card.Content>
    </Card>
  );
}
