import { useTranslation } from "react-i18next";
import { Button } from "@/shared/ui/button";
import { Separator } from "@/shared/ui/separator";

interface ProfileEditActionsProps {
  isPending: boolean;
  onCancel: () => void;
}

export function ProfileEditActions({ isPending, onCancel }: ProfileEditActionsProps) {
  const { t } = useTranslation();

  return (
    <>
      <Separator />
      <div className="flex items-center justify-end gap-3 pt-1">
        <Button type="button" variant="outline" size="lg" onClick={onCancel} disabled={isPending}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" size="lg" isLoading={isPending}>
          {t("profile.saveChanges")}
        </Button>
      </div>
    </>
  );
}
