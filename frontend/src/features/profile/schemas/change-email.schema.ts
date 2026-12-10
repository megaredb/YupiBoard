import { z } from "zod";
import type { TranslationKey } from "@/shared/i18n/translation-key";
import { emailSchema } from "@/shared/lib/validators/email";
import { PASSWORD_LIMITS } from "@/shared/lib/validators/password";

export function createChangeEmailSchema(requiresPassword: boolean) {
  return z.object({
    newEmail: emailSchema,
    currentPassword: requiresPassword
      ? z
          .string()
          .min(1, "validation.passwordRequired" satisfies TranslationKey)
          .max(PASSWORD_LIMITS.max)
      : z.string().max(PASSWORD_LIMITS.max),
  });
}

export type ChangeEmailFormValues = z.infer<ReturnType<typeof createChangeEmailSchema>>;
