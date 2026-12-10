import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { AdminAuditLogRead } from "@/shared/api/generated/model";
import { formatShortDateTime } from "@/shared/lib/format/format-date";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Card } from "@/shared/ui/card";
import { Skeleton } from "@/shared/ui/skeleton";
import { useAuditLogs } from "@/features/moderation/hooks/use-audit-logs";

function AuditLogRow({ log }: { log: AdminAuditLogRead }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border p-3 text-sm">
      <div className="space-y-0.5">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="muted">{log.action_type}</Badge>
          <span className="text-xs text-muted-foreground">{log.target_entity}</span>
        </div>
        {log.justification_reason && (
          <p className="text-muted-foreground">{log.justification_reason}</p>
        )}
      </div>
      <span className="text-xs text-muted-foreground">{formatShortDateTime(log.executed_at)}</span>
    </div>
  );
}

function AuditLogsList({
  isPending,
  items,
}: {
  isPending: boolean;
  items: readonly AdminAuditLogRead[];
}) {
  const { t } = useTranslation();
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
  const { data, isPending } = useAuditLogs(page);
  const items = data?.items ?? [];
  const totalPages = data?.total_pages ?? 1;

  const handlePrev = () => setPage((p) => Math.max(1, p - 1));
  const handleNext = () => setPage((p) => Math.min(totalPages, p + 1));

  return (
    <Card size="lg">
      <Card.Header>
        <Card.Title size="lg">{t("moderation.auditLogs.title")}</Card.Title>
        <Card.Description>{t("moderation.auditLogs.description")}</Card.Description>
      </Card.Header>
      <Card.Content className="space-y-3">
        <AuditLogsList isPending={isPending} items={items} />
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
