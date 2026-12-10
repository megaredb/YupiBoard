import { useNavigate } from "@tanstack/react-router";
import { Bell, BellOff } from "lucide-react";
import { useTranslation } from "react-i18next";
import { cn } from "@/shared/lib/cn";
import { Button } from "@/shared/ui/button";
import { useCurrentUser } from "@/features/auth";
import { useToggleSubscription } from "@/features/profile/hooks/use-toggle-subscription";

interface SubscribeButtonProps {
  organizerId: string;
  isFollowing: boolean;
  className?: string;
}

export function SubscribeButton({ organizerId, isFollowing, className }: SubscribeButtonProps) {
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
  const Icon = isFollowing ? BellOff : Bell;

  return (
    <Button
      type="button"
      size="lg"
      variant={isFollowing ? "outline" : "default"}
      disabled={isPending}
      aria-pressed={isFollowing}
      onClick={handleClick}
      className={cn("h-10 rounded-full px-4", className)}
    >
      <Icon aria-hidden />
      {isFollowing ? t("profile.public.unsubscribe") : t("profile.public.subscribeToUpdates")}
    </Button>
  );
}
