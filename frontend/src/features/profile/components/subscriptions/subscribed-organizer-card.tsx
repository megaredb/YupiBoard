import { Link } from "@tanstack/react-router";
import { MapPin, Shield } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { SubscribedOrganizerRead } from "@/shared/api/generated/model";
import { Card } from "@/shared/ui/card";
import { useCityLabel } from "@/features/locations";
import { SubscribeButton } from "@/features/profile/components/subscribe-button";
import { formatMemberSince, formatRating, getFullName, UserAvatar } from "@/features/users";

interface SubscribedOrganizerCardProps {
  organizer: SubscribedOrganizerRead;
}

export function SubscribedOrganizerCard({ organizer }: SubscribedOrganizerCardProps) {
  const { t } = useTranslation();
  const name = getFullName(organizer) ?? t("profile.public.unnamedUser");
  const cityLabel = useCityLabel(organizer.city);
  const rating = formatRating(organizer.rating_as_organizer);
  const ratingLabel = rating
    ? t("profile.subscriptions.rating", {
        rating,
        count: organizer.rating_as_organizer_count ?? 0,
      })
    : t("profile.subscriptions.noRating");

  return (
    <Card>
      <Card.Content className="flex flex-col gap-4 sm:flex-row sm:items-center">
        <Link
          to="/users/$userId"
          params={{ userId: organizer.id }}
          className="flex min-w-0 flex-1 items-center gap-4 rounded-lg outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <UserAvatar name={name} avatarUrl={organizer.avatar_url} className="size-14 shrink-0" />
          <div className="min-w-0 space-y-1">
            <p className="truncate text-base font-semibold text-foreground">{name}</p>
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
              {cityLabel && (
                <span className="inline-flex items-center gap-1">
                  <MapPin aria-hidden className="size-3.5" />
                  {cityLabel}
                </span>
              )}
              <span className="inline-flex items-center gap-1">
                <Shield aria-hidden className="size-3.5 text-primary" />
                {ratingLabel}
              </span>
            </p>
            <p className="text-xs text-muted-foreground">
              {t("profile.subscriptions.since", {
                date: formatMemberSince(organizer.subscribed_at),
              })}
            </p>
          </div>
        </Link>
        <SubscribeButton organizerId={organizer.id} isFollowing className="sm:shrink-0" />
      </Card.Content>
    </Card>
  );
}
