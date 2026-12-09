import { useNavigate } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/ui/button";
import { useCurrentUser } from "@/features/auth";
import { useToggleSubscription } from "@/features/profile/hooks/use-toggle-subscription";

interface SubscribeButtonProps {
  organizerId: string;
  isFollowing: boolean;
}

export function SubscribeButton({ organizerId, isFollowing }: SubscribeButtonProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const currentUser = useCurrentUser();
  const { toggle, isPending } = useToggleSubscription(organizerId);

  if (currentUser?.id === organizerId) return null;

  const handleClick = () => {
    if (!currentUser) {
      void navigate({ to: "/login", search: { redirect: `/users/${organizerId}` } });
      return;
    }
    toggle(isFollowing);
  };

  return (
    <div className="flex justify-center">
      <Button
        type="button"
        variant={isFollowing ? "outline" : "default"}
        disabled={isPending}
        onClick={handleClick}
        className={
          isFollowing
            ? "min-w-44 rounded-xl border-border bg-card px-6 text-primary shadow-xs hover:bg-muted/60 hover:text-primary"
            : "min-w-44 rounded-xl px-6 shadow-xs"
        }
      >
        {isFollowing ? t("profile.public.unsubscribe") : t("profile.public.subscribeToUpdates")}
      </Button>
    </div>
  );
}
