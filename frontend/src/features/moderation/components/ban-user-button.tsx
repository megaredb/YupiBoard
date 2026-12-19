import { useState, type ChangeEvent } from "react";
import { Ban } from "lucide-react";
import { useTranslation } from "react-i18next";
import { FormField } from "@/shared/components/form-field";
import { Button } from "@/shared/ui/button";
import { Dialog } from "@/shared/ui/dialog";
import { Textarea } from "@/shared/ui/textarea";
import { useCurrentUser } from "@/features/auth";
import { useBanUser } from "@/features/moderation/hooks/use-ban-user";

const BAN_REASON_MIN = 3;
const BAN_REASON_MAX = 1000;
/** Same shape as the subscribe button it sits next to on a profile. */
const TRIGGER_CLASS = "h-10 rounded-full px-4";

interface BanUserButtonProps {
  userId: string;
  isBanned?: boolean;
}

interface BanUserDialogProps {
  reason: string;
  isPending: boolean;
  onReasonChange: (event: ChangeEvent<HTMLTextAreaElement>) => void;
  onClose: () => void;
  onSubmit: () => void;
}

function BanUserDialog({
  reason,
  isPending,
  onReasonChange,
  onClose,
  onSubmit,
}: BanUserDialogProps) {
  const { t } = useTranslation();
  const canSubmit = reason.trim().length >= BAN_REASON_MIN;
  const handleOpenChange = (open: boolean) => {
    if (!open && !isPending) onClose();
  };

  return (
    <Dialog open onOpenChange={handleOpenChange}>
      <Dialog.Content closeLabel={t("common.close")}>
        <Dialog.Header>
          <Dialog.Title>{t("moderation.banDialog.title")}</Dialog.Title>
          <Dialog.Description>{t("moderation.banDialog.description")}</Dialog.Description>
        </Dialog.Header>
        <FormField label={t("moderation.banDialog.reasonLabel")} isRequired>
          {(control) => (
            <Textarea
              {...control}
              rows={3}
              maxLength={BAN_REASON_MAX}
              placeholder={t("moderation.banDialog.reasonPlaceholder")}
              value={reason}
              onChange={onReasonChange}
              disabled={isPending}
            />
          )}
        </FormField>
        <Dialog.Footer className="pt-2">
          <Button type="button" variant="outline" onClick={onClose} disabled={isPending}>
            {t("common.cancel")}
          </Button>
          <Button
            type="button"
            variant="destructive"
            disabled={!canSubmit}
            isLoading={isPending}
            onClick={onSubmit}
          >
            {t("moderation.banDialog.confirm")}
          </Button>
        </Dialog.Footer>
      </Dialog.Content>
    </Dialog>
  );
}

/** Shown on public user profiles exclusively to administrators (SRS 3.2.24). */
export function BanUserButton({ userId, isBanned = false }: BanUserButtonProps) {
  const { t } = useTranslation();
  const currentUser = useCurrentUser();
  const [isOpen, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const { banUser, isPending } = useBanUser(() => {
    setReason("");
    setOpen(false);
  });

  if (!currentUser?.is_superuser || currentUser.id === userId) return null;

  if (isBanned) {
    return (
      <Button type="button" variant="destructive" size="lg" className={TRIGGER_CLASS} disabled>
        <Ban aria-hidden />
        {t("moderation.banDialog.alreadyBanned")}
      </Button>
    );
  }

  const handleOpen = () => {
    setReason("");
    setOpen(true);
  };
  const handleReasonChange = (event: ChangeEvent<HTMLTextAreaElement>) =>
    setReason(event.target.value);
  const handleClose = () => setOpen(false);
  const handleBanUser = () => banUser(userId, reason);

  return (
    <>
      <Button
        type="button"
        variant="destructive"
        size="lg"
        className={TRIGGER_CLASS}
        onClick={handleOpen}
      >
        <Ban aria-hidden />
        {t("moderation.banDialog.trigger")}
      </Button>
      {isOpen && (
        <BanUserDialog
          reason={reason}
          isPending={isPending}
          onReasonChange={handleReasonChange}
          onClose={handleClose}
          onSubmit={handleBanUser}
        />
      )}
    </>
  );
}
