import { useTranslation } from "react-i18next";
import { FormAlert } from "@/shared/components/form-alert";
import { showToast } from "@/shared/lib/toast/toast-store";
import { useSignedInUser } from "@/features/auth";
import { AccountPasswordDialog } from "@/features/profile/components/account-password-dialog";
import { BannerPicker } from "@/features/profile/components/banner-picker";
import { ChangeEmailDialog } from "@/features/profile/components/change-email-dialog";
import { ProfileAvatar } from "@/features/profile/components/profile-avatar";
import { ProfileBanner } from "@/features/profile/components/profile-banner";
import { ProfileEditForm } from "@/features/profile/components/profile-edit-form";
import { ProfileOverview } from "@/features/profile/components/profile-overview";
import { ProfileSummaryCard } from "@/features/profile/components/profile-summary-card";
import { useEmailDialog } from "@/features/profile/hooks/use-email-dialog";
import { usePasswordDialog } from "@/features/profile/hooks/use-password-dialog";
import { useProfileEditMode } from "@/features/profile/hooks/use-profile-edit-mode";
import { useUpdateProfile } from "@/features/profile/hooks/use-update-profile";
import type { ProfileFormValues } from "@/features/profile/schemas/profile.schema";
import { getDisplayName } from "@/features/users";

export function ProfilePage() {
  const { t } = useTranslation();
  const user = useSignedInUser();
  const editMode = useProfileEditMode();
  const email = useEmailDialog();
  const password = usePasswordDialog();

  const handleSaved = () => {
    editMode.stopEditing();
    showToast(t("profile.updatedMessage"));
  };
  const { updateProfile, isPending, errorKey } = useUpdateProfile(handleSaved);
  const handleSubmit = (values: ProfileFormValues, onError: (error: unknown) => void) =>
    updateProfile(
      { values, avatar: editMode.pickedAvatar, banner: editMode.pickedBanner },
      { onError },
    );

  return (
    <div className="space-y-6 pb-12">
      {editMode.isEditing ? (
        <BannerPicker
          currentUrl={user.banner_url}
          value={editMode.pickedBanner}
          onChange={editMode.setPickedBanner}
          isDisabled={isPending}
        />
      ) : (
        <ProfileBanner imageUrl={user.banner_url} />
      )}
      <div className="mx-auto -mt-20 max-w-3xl space-y-6 px-4 sm:px-6 desktop:max-w-6xl desktop:px-10">
        <ProfileSummaryCard
          user={user}
          name={getDisplayName(user)}
          avatar={
            <ProfileAvatar
              user={user}
              isEditing={editMode.isEditing}
              pickedAvatar={editMode.pickedAvatar}
              onPick={editMode.setPickedAvatar}
              isDisabled={isPending}
            />
          }
        />
        {errorKey && <FormAlert message={t(errorKey)} />}
        {editMode.isEditing ? (
          <ProfileEditForm
            user={user}
            isPending={isPending}
            onSubmit={handleSubmit}
            onCancel={editMode.stopEditing}
            onChangePassword={password.open}
          />
        ) : (
          <ProfileOverview
            user={user}
            onEdit={editMode.startEditing}
            onChangeEmail={email.open}
            onChangePassword={password.open}
          />
        )}
      </div>
      <ChangeEmailDialog hasPassword={user.has_password} dialog={email} />
      <AccountPasswordDialog user={user} dialog={password} />
    </div>
  );
}
