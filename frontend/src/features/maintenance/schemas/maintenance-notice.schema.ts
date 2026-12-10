import { z } from "zod";
import type { TranslationKey } from "@/shared/i18n/translation-key";

/** Mirrors `MaintenanceNoticeCreate` on the backend. */
export const MAINTENANCE_NOTICE_LIMITS = {
  titleMin: 3,
  titleMax: 150,
  messageMin: 3,
  messageMax: 2000,
} as const;

const MESSAGES = {
  required: "validation.required",
  titleLength: "validation.noticeTitleLength",
  messageLength: "validation.noticeMessageLength",
  endAfterStart: "validation.endAfterStart",
} as const satisfies Record<string, TranslationKey>;

function endsAfterStart({ startsAt, endsAt }: { startsAt: string; endsAt: string }): boolean {
  return !startsAt || !endsAt || new Date(endsAt).getTime() > new Date(startsAt).getTime();
}

export const maintenanceNoticeSchema = z
  .object({
    title: z
      .string()
      .trim()
      .min(MAINTENANCE_NOTICE_LIMITS.titleMin, MESSAGES.titleLength)
      .max(MAINTENANCE_NOTICE_LIMITS.titleMax, MESSAGES.titleLength),
    message: z
      .string()
      .trim()
      .min(MAINTENANCE_NOTICE_LIMITS.messageMin, MESSAGES.messageLength)
      .max(MAINTENANCE_NOTICE_LIMITS.messageMax, MESSAGES.messageLength),
    startsAt: z.string().min(1, MESSAGES.required),
    endsAt: z.string().min(1, MESSAGES.required),
  })
  .refine(endsAfterStart, { path: ["endsAt"], message: MESSAGES.endAfterStart });

export type MaintenanceNoticeFormInput = z.input<typeof maintenanceNoticeSchema>;
export type MaintenanceNoticeFormValues = z.output<typeof maintenanceNoticeSchema>;
