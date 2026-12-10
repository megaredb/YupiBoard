import type { TranslationKey } from "@/shared/i18n/translation-key";
import { REPORT_STATUS_LABEL_KEYS } from "@/features/moderation/lib/report-label-keys";

// INTERIM: the API types `action_type`, `target_entity` and `justification_reason` as plain
// strings; the backend should expose its AuditActionType enum. These mirror the backend values,
// and anything unknown is shown as sent.
const ACTION_LABEL_KEYS: Readonly<Record<string, TranslationKey>> = {
  EVENT_APPROVED: "moderation.auditLogs.actions.eventApproved",
  EVENT_REJECTED: "moderation.auditLogs.actions.eventRejected",
  EVENT_AUTO_REJECTED: "moderation.auditLogs.actions.eventAutoRejected",
  USER_VIOLATION_RECORDED: "moderation.auditLogs.actions.userViolationRecorded",
  USER_AUTO_BANNED: "moderation.auditLogs.actions.userAutoBanned",
  USER_AUTO_UNBANNED: "moderation.auditLogs.actions.userAutoUnbanned",
  USER_BANNED: "moderation.auditLogs.actions.userBanned",
  BAN_EXPIRED: "moderation.auditLogs.actions.banExpired",
  COMPLAINT_RESOLVED: "moderation.auditLogs.actions.complaintResolved",
  USER_DELETED: "moderation.auditLogs.actions.userDeleted",
};

const TARGET_LABEL_KEYS: Readonly<Record<string, TranslationKey>> = {
  Event: "moderation.auditLogs.targets.event",
  User: "moderation.auditLogs.targets.user",
  Complaint: "moderation.auditLogs.targets.complaint",
};

// Complaint resolutions store the complaint status as their justification.
const REASON_LABEL_KEYS: Readonly<Record<string, TranslationKey>> = REPORT_STATUS_LABEL_KEYS;

export type AuditLabel = { kind: "key"; key: TranslationKey } | { kind: "raw"; text: string };

function toLabel(map: Readonly<Record<string, TranslationKey>>, value: string): AuditLabel {
  const key = map[value];
  return key ? { kind: "key", key } : { kind: "raw", text: value };
}

export function getAuditActionLabel(actionType: string): AuditLabel {
  return toLabel(ACTION_LABEL_KEYS, actionType);
}

export function getAuditTargetLabel(targetEntity: string): AuditLabel {
  return toLabel(TARGET_LABEL_KEYS, targetEntity);
}

export function getAuditReasonLabel(reason: string): AuditLabel {
  return toLabel(REASON_LABEL_KEYS, reason);
}
