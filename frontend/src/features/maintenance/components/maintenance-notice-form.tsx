import { useState, type ChangeEvent, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import type { MaintenanceNoticeCreate } from "@/shared/api/generated/model";
import { TextField } from "@/shared/components/text-field";
import { Button } from "@/shared/ui/button";

interface MaintenanceNoticeFormProps {
  isCreating: boolean;
  onCreate: (data: MaintenanceNoticeCreate) => void;
}

const EMPTY_FORM = { title: "", message: "", startsAt: "", endsAt: "" };

export function MaintenanceNoticeForm({ isCreating, onCreate }: MaintenanceNoticeFormProps) {
  const { t } = useTranslation();
  const [form, setForm] = useState(EMPTY_FORM);

  const updateField =
    (field: keyof typeof EMPTY_FORM) => (event: ChangeEvent<HTMLInputElement>) => {
      setForm((prev) => ({ ...prev, [field]: event.target.value }));
    };

  const canSubmit =
    form.title.trim().length >= 3 &&
    form.message.trim().length >= 3 &&
    Boolean(form.startsAt) &&
    Boolean(form.endsAt) &&
    new Date(form.endsAt).getTime() > new Date(form.startsAt).getTime();

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canSubmit) return;
    onCreate({
      title: form.title.trim(),
      message: form.message.trim(),
      starts_at: new Date(form.startsAt).toISOString(),
      ends_at: new Date(form.endsAt).toISOString(),
      is_active: true,
    });
    setForm(EMPTY_FORM);
  };

  return (
    <form className="grid grid-cols-1 gap-4 sm:grid-cols-2" onSubmit={handleSubmit}>
      <TextField
        label={t("moderation.maintenance.titleLabel")}
        maxLength={150}
        isRequired
        value={form.title}
        onChange={updateField("title")}
        disabled={isCreating}
      />
      <TextField
        label={t("moderation.maintenance.messageLabel")}
        maxLength={2000}
        isRequired
        value={form.message}
        onChange={updateField("message")}
        disabled={isCreating}
      />
      <TextField
        label={t("moderation.maintenance.startsAtLabel")}
        type="datetime-local"
        isRequired
        value={form.startsAt}
        onChange={updateField("startsAt")}
        disabled={isCreating}
      />
      <TextField
        label={t("moderation.maintenance.endsAtLabel")}
        type="datetime-local"
        isRequired
        value={form.endsAt}
        onChange={updateField("endsAt")}
        disabled={isCreating}
      />
      <div className="sm:col-span-2">
        <Button type="submit" disabled={!canSubmit} isLoading={isCreating}>
          {t("moderation.maintenance.createAction")}
        </Button>
      </div>
    </form>
  );
}
