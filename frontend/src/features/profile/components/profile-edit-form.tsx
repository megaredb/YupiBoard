import { Lock } from "lucide-react";
import { FormProvider, useWatch } from "react-hook-form";
import { useTranslation } from "react-i18next";
import type { UserRead } from "@/shared/api/generated/model";
import { FormField } from "@/shared/components/form-field";
import { TextField } from "@/shared/components/text-field";
import { useAppForm } from "@/shared/hooks/use-app-form";
import { useFieldError } from "@/shared/i18n/use-field-error";
import { applyServerFieldErrors } from "@/shared/lib/form/apply-server-field-errors";
import { CONTACT_INFO_MAX_LENGTH } from "@/shared/lib/validators/contact-info";
import { Card } from "@/shared/ui/card";
import { Textarea } from "@/shared/ui/textarea";
import { PersonNameFields } from "@/features/profile/components/person-name-fields";
import { ProfileCityField } from "@/features/profile/components/profile-city-field";
import { ProfileEditActions } from "@/features/profile/components/profile-edit-actions";
import {
  BIO_MAX_LENGTH,
  profileSchema,
  type ProfileFormValues,
} from "@/features/profile/schemas/profile.schema";

interface ProfileEditFormProps {
  user: UserRead;
  isPending: boolean;
  onSubmit: (values: ProfileFormValues, onError: (error: unknown) => void) => void;
  onCancel: () => void;
  onChangePassword: () => void;
}

/** Desktop: names share a row, bio and actions span both columns, short fields pair up. */
const FORM_GRID_CLASS =
  "mt-2 space-y-5 desktop:grid desktop:grid-cols-2 desktop:gap-5 desktop:space-y-0";
const NAME_ROW_CLASS =
  "space-y-5 desktop:col-span-2 desktop:grid desktop:grid-cols-2 desktop:gap-5 desktop:space-y-0";

const SERVER_FIELDS = ["first_name", "last_name", "bio", "city", "contact_info"] as const;

function toDefaultValues(user: UserRead): ProfileFormValues {
  return {
    first_name: user.first_name ?? "",
    last_name: user.last_name ?? "",
    bio: user.bio ?? "",
    contact_info: user.contact_info ?? "",
    city: user.city ?? "",
  };
}

function EditFormHeader() {
  const { t } = useTranslation();

  return (
    <div className="flex items-center justify-between gap-4">
      <h2 className="text-lg font-semibold text-foreground">{t("profile.editProfile")}</h2>
      <span className="text-xs text-muted-foreground">
        <span aria-hidden className="text-destructive">
          {"*"}
        </span>{" "}
        {t("common.requiredFields").replace(/^\*\s*/, "")}
      </span>
    </div>
  );
}

export function ProfileEditForm(props: ProfileEditFormProps) {
  const { user, isPending } = props;
  const { t } = useTranslation();
  const fieldError = useFieldError();
  const form = useAppForm(profileSchema, { defaultValues: toDefaultValues(user) });
  const { errors } = form.formState;
  const bioLength = useWatch({ control: form.control, name: "bio" }).length;
  const submit = form.handleSubmit((values) =>
    props.onSubmit(values, (error) => applyServerFieldErrors(error, SERVER_FIELDS, form.setError)),
  );

  return (
    <Card size="lg">
      <Card.Content>
        <EditFormHeader />
        <FormProvider {...form}>
          <form noValidate className={FORM_GRID_CLASS} onSubmit={submit}>
            <PersonNameFields isPending={isPending} className={NAME_ROW_CLASS} />
            <FormField
              label={t("profile.fields.bio")}
              optionalText={t("common.optional")}
              hint={t("profile.bioHint")}
              error={fieldError(errors.bio?.message)}
              counter={`${bioLength}/${BIO_MAX_LENGTH}`}
              className="desktop:col-span-2"
            >
              {(fieldControl) => (
                <Textarea
                  {...fieldControl}
                  maxLength={BIO_MAX_LENGTH}
                  disabled={isPending}
                  {...form.register("bio")}
                />
              )}
            </FormField>
            <TextField
              label={t("profile.fields.contactInfo")}
              autoComplete="tel"
              maxLength={CONTACT_INFO_MAX_LENGTH}
              error={fieldError(errors.contact_info?.message)}
              disabled={isPending}
              {...form.register("contact_info")}
            />
            <TextField
              label={t("profile.fields.email")}
              value={user.email}
              readOnly
              disabled
              startIcon={<Lock />}
              hint={t("profile.emailLinkedNote")}
            />
            <ProfileCityField isPending={isPending} />
            <div className="desktop:col-span-2">
              <ProfileEditActions
                isPending={isPending}
                onCancel={props.onCancel}
                onChangePassword={props.onChangePassword}
              />
            </div>
          </form>
        </FormProvider>
      </Card.Content>
    </Card>
  );
}
