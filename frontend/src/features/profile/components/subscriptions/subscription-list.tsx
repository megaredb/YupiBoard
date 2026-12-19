import { Link } from "@tanstack/react-router";
import { ArrowUpRight, BellRing } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { SubscribedOrganizerRead } from "@/shared/api/generated/model";
import { cn } from "@/shared/lib/cn";
import type { ListState } from "@/shared/lib/list-state";
import { Button } from "@/shared/ui/button";
import { buttonVariants } from "@/shared/ui/button-variants";
import { Skeleton } from "@/shared/ui/skeleton";
import { StatusMessage } from "@/shared/ui/status-message";
import { SubscribedOrganizerCard } from "@/features/profile/components/subscriptions/subscribed-organizer-card";

interface SubscriptionListProps {
  state: ListState<SubscribedOrganizerRead>;
  isRefreshing: boolean;
}

const SKELETON_COUNT = 4;

export function SubscriptionList({ state, isRefreshing }: SubscriptionListProps) {
  const { t } = useTranslation();

  if (state.status === "error") {
    return (
      <StatusMessage
        title={t("common.loadFailed")}
        action={
          <Button variant="outline" onClick={state.retry}>
            {t("common.retry")}
          </Button>
        }
      />
    );
  }
  if (state.status === "pending") {
    return (
      <div aria-busy className="grid gap-3 desktop:grid-cols-2">
        {Array.from({ length: SKELETON_COUNT }, (_, index) => (
          <Skeleton key={index} className="h-24 w-full rounded-xl" />
        ))}
      </div>
    );
  }
  if (state.items.length === 0) {
    return (
      <StatusMessage
        icon={<BellRing aria-hidden className="size-12 stroke-[1.5]" />}
        title={t("profile.subscriptions.emptyTitle")}
        description={t("profile.subscriptions.emptyDescription")}
        action={
          <Link to="/events" className={buttonVariants({ variant: "default" })}>
            {t("profile.subscriptions.browseEvents")}
            <ArrowUpRight aria-hidden className="size-4" />
          </Link>
        }
      />
    );
  }

  return (
    <ul
      className={cn(
        "grid gap-3 transition-opacity desktop:grid-cols-2",
        isRefreshing && "opacity-60",
      )}
    >
      {state.items.map((organizer) => (
        <li key={organizer.id}>
          <SubscribedOrganizerCard organizer={organizer} />
        </li>
      ))}
    </ul>
  );
}
