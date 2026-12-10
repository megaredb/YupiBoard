import { Megaphone } from "lucide-react";
import { useTranslation } from "react-i18next";
import { formatShortDateTime } from "@/shared/lib/format/format-date";

interface CurrentPromotionNoteProps {
  promotedUntil: string | null | undefined;
}

export function CurrentPromotionNote({ promotedUntil }: CurrentPromotionNoteProps) {
  const { t } = useTranslation();
  if (!promotedUntil) return null;

  return (
    <p className="flex items-start gap-2 rounded-xl bg-primary/10 p-3 text-sm text-foreground">
      <Megaphone aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
      <span>
        {t("promotions.dialog.currentUntil", { date: formatShortDateTime(promotedUntil) })}
      </span>
    </p>
  );
}
