import { ShieldCheck } from "lucide-react";
import { FormProvider } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { FormAlert } from "@/shared/components/form-alert";
import { useAppForm } from "@/shared/hooks/use-app-form";
import type { TranslationKey } from "@/shared/i18n/translation-key";
import { Button } from "@/shared/ui/button";
import { CoverSection } from "@/features/events/components/create-event/cover-section";
import { GeneralSection } from "@/features/events/components/create-event/general-section";
import { PlayersSection } from "@/features/events/components/create-event/players-section";
import { ScheduleSection } from "@/features/events/components/create-event/schedule-section";
import {
  CREATE_EVENT_LIMITS,
  createEventSchema,
  type CreateEventFormInput,
  type CreateEventFormValues,
} from "@/features/events/schemas/create-event.schema";
import { usePreferredCity } from "@/features/locations";

interface CreateEventFormProps {
  isPending: boolean;
  isDisabled: boolean;
  errorKey: TranslationKey | null;
  onSubmit: (values: CreateEventFormValues) => void;
  onCancel: () => void;
}

const DEFAULT_VALUES: Omit<CreateEventFormInput, "city"> = {
  title: "",
  gameTitle: "",
  description: "",
  date: "",
  time: "",
  durationHours: CREATE_EVENT_LIMITS.durationDefault,
  venueName: "",
  address: "",
  addressLocation: null,
  maxPlayers: CREATE_EVENT_LIMITS.playersMin,
  price: 0,
  coverImage: null,
};

export function CreateEventForm({
  isPending,
  isDisabled,
  errorKey,
  onSubmit,
  onCancel,
}: CreateEventFormProps) {
  const { t } = useTranslation();
  const preferredCity = usePreferredCity();
  const form = useAppForm(createEventSchema, {
    defaultValues: { ...DEFAULT_VALUES, city: preferredCity?.canonical_name ?? "" },
  });

  return (
    <FormProvider {...form}>
      <form
        noValidate
        onSubmit={form.handleSubmit(onSubmit)}
        className="space-y-5 desktop:grid desktop:grid-cols-2 desktop:gap-5 desktop:space-y-0"
      >
        <GeneralSection />
        <ScheduleSection />
        <PlayersSection />
        <CoverSection />
        {errorKey && <FormAlert message={t(errorKey)} className="desktop:col-span-2" />}

        <div className="space-y-3 border-t pt-5 desktop:col-span-2">
          <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-end">
            <div className="flex flex-col-reverse gap-3 sm:flex-row">
              <Button
                type="button"
                variant="outline"
                size="xl"
                className="w-full sm:w-auto"
                onClick={onCancel}
              >
                {t("common.cancel")}
              </Button>
              <Button
                type="submit"
                size="xl"
                className="w-full sm:w-auto"
                isLoading={isPending}
                disabled={isDisabled}
              >
                {t("events.create.submit")}
              </Button>
            </div>
          </div>
          <p className="flex items-center justify-end gap-1.5 text-xs text-muted-foreground">
            <ShieldCheck aria-hidden className="size-3.5" />
            {t("events.create.reviewNote")}
          </p>
        </div>
      </form>
    </FormProvider>
  );
}
