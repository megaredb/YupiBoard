import { useState } from "react";
import { Megaphone } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { cn } from "@/shared/lib/cn";
import { Button } from "@/shared/ui/button";
import { PromoteEventDialog } from "@/features/promotions/components/promote-event-dialog";
import { canPromoteEvent } from "@/features/promotions/lib/can-promote-event";

interface PromoteEventButtonProps {
  event: EventRead;
  isCompact?: boolean;
  className?: string;
}

export function PromoteEventButton({
  event,
  isCompact = false,
  className,
}: PromoteEventButtonProps) {
  const { t } = useTranslation();
  const [isOpen, setOpen] = useState(false);
  const handleOpen = () => setOpen(true);
  const handleClose = () => setOpen(false);
  if (!canPromoteEvent(event)) return null;

  return (
    <>
      <Button
        variant="secondary"
        size={isCompact ? "lg" : "xl"}
        className={cn("text-sm shadow-sm", className)}
        onClick={handleOpen}
      >
        <Megaphone aria-hidden />
        {event.is_promoted ? t("promotions.extendButton") : t("promotions.button")}
      </Button>
      {isOpen && <PromoteEventDialog event={event} onClose={handleClose} />}
    </>
  );
}
