import { useState, type ChangeEvent } from "react";
import { Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { TextField } from "@/shared/components/text-field";
import { PASSWORD_LIMITS } from "@/shared/lib/validators/password";
import { Button } from "@/shared/ui/button";
import { Card } from "@/shared/ui/card";
import { Dialog } from "@/shared/ui/dialog";
import { useDeleteAccount } from "@/features/profile/hooks/use-delete-account";

interface DeleteAccountSectionProps {
  hasPassword: boolean;
}

interface DeleteAccountDialogProps {
  hasPassword: boolean;
  password: string;
  isPending: boolean;
  onPasswordChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onClose: () => void;
  onConfirm: () => void;
}

function DeleteAccountDialog({
  hasPassword,
  password,
  isPending,
  onPasswordChange,
  onClose,
  onConfirm,
}: DeleteAccountDialogProps) {
  const { t } = useTranslation();
  const canConfirm = !hasPassword || password.length > 0;
  const handleOpenChange = (open: boolean) => {
    if (!open && !isPending) onClose();
  };

  return (
    <Dialog open onOpenChange={handleOpenChange}>
      <Dialog.Content closeLabel={t("common.close")}>
        <Dialog.Header>
          <Dialog.Title>{t("profile.deleteAccount.confirmTitle")}</Dialog.Title>
          <Dialog.Description>{t("profile.deleteAccount.confirmDescription")}</Dialog.Description>
        </Dialog.Header>
        {hasPassword && (
          <TextField
            label={t("profile.deleteAccount.passwordLabel")}
            type="password"
            autoComplete="current-password"
            maxLength={PASSWORD_LIMITS.max}
            isRequired
            value={password}
            onChange={onPasswordChange}
            disabled={isPending}
          />
        )}
        <Dialog.Footer className="pt-2">
          <Button type="button" variant="outline" onClick={onClose} disabled={isPending}>
            {t("common.cancel")}
          </Button>
          <Button
            type="button"
            variant="destructive"
            disabled={!canConfirm}
            isLoading={isPending}
            onClick={onConfirm}
          >
            {t("profile.deleteAccount.confirm")}
          </Button>
        </Dialog.Footer>
      </Dialog.Content>
    </Dialog>
  );
}

export function DeleteAccountSection({ hasPassword }: DeleteAccountSectionProps) {
  const { t } = useTranslation();
  const [isConfirming, setConfirming] = useState(false);
  const [password, setPassword] = useState("");
  const { deleteAccount, isPending } = useDeleteAccount();

  const handleAskDelete = () => {
    setPassword("");
    setConfirming(true);
  };
  const handlePasswordChange = (event: ChangeEvent<HTMLInputElement>) =>
    setPassword(event.target.value);
  const handleCloseDialog = () => setConfirming(false);
  const handleConfirmDelete = () => deleteAccount(hasPassword ? { password } : undefined);

  return (
    <Card size="lg" className="border-destructive/30">
      <Card.Header>
        <Card.Title size="lg">{t("profile.deleteAccount.title")}</Card.Title>
        <Card.Description>{t("profile.deleteAccount.description")}</Card.Description>
      </Card.Header>
      <Card.Content className="flex justify-center">
        <Button
          type="button"
          variant="destructive"
          size="lg"
          isLoading={isPending}
          onClick={handleAskDelete}
        >
          <Trash2 aria-hidden />
          {t("profile.deleteAccount.action")}
        </Button>
      </Card.Content>
      {isConfirming && (
        <DeleteAccountDialog
          hasPassword={hasPassword}
          password={password}
          isPending={isPending}
          onPasswordChange={handlePasswordChange}
          onClose={handleCloseDialog}
          onConfirm={handleConfirmDelete}
        />
      )}
    </Card>
  );
}
