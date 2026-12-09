import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import {
  getListMySubscriptionsApiV1UsersMeSubscriptionsGetQueryKey,
  useSubscribeToOrganizerApiV1UsersOrganizerIdSubscriptionPost,
  useUnsubscribeFromOrganizerApiV1UsersOrganizerIdSubscriptionDelete,
} from "@/shared/api/generated/endpoints/subscriptions/subscriptions";
import { getGetUserApiV1UsersUserIdGetQueryKey } from "@/shared/api/generated/endpoints/users/users";
import type { UserPublicRead } from "@/shared/api/generated/model";
import { showToast } from "@/shared/lib/toast/toast-store";

interface ToggleSubscription {
  toggle: (currentlyFollowing: boolean) => void;
  isPending: boolean;
}

export function useToggleSubscription(organizerId: string): ToggleSubscription {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const userQueryKey = getGetUserApiV1UsersUserIdGetQueryKey(organizerId);

  const updateUserCache = (isFollowing: boolean, followersCount?: number) => {
    queryClient.setQueryData<UserPublicRead>(userQueryKey, (prev) =>
      prev
        ? {
            ...prev,
            is_following: isFollowing,
            followers_count: followersCount ?? prev.followers_count,
          }
        : prev,
    );
  };

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: userQueryKey });
    void queryClient.invalidateQueries({
      queryKey: getListMySubscriptionsApiV1UsersMeSubscriptionsGetQueryKey(),
    });
  };

  const subscribe = useSubscribeToOrganizerApiV1UsersOrganizerIdSubscriptionPost({
    mutation: {
      onMutate: async () => {
        await queryClient.cancelQueries({ queryKey: userQueryKey });
        const previous = queryClient.getQueryData<UserPublicRead>(userQueryKey);
        updateUserCache(true);
        return { previous };
      },
      onSuccess: (data) => {
        updateUserCache(data.is_following, data.followers_count);
        showToast(t("profile.public.subscribedToast"));
      },
      onError: (_error, _vars, context) => {
        if (context?.previous) queryClient.setQueryData(userQueryKey, context.previous);
        showToast(t("profile.public.subscriptionFailed"), { tone: "error" });
      },
      onSettled: invalidate,
    },
  });

  const unsubscribe = useUnsubscribeFromOrganizerApiV1UsersOrganizerIdSubscriptionDelete({
    mutation: {
      onMutate: async () => {
        await queryClient.cancelQueries({ queryKey: userQueryKey });
        const previous = queryClient.getQueryData<UserPublicRead>(userQueryKey);
        updateUserCache(false);
        return { previous };
      },
      onSuccess: (data) => {
        updateUserCache(data.is_following, data.followers_count);
        showToast(t("profile.public.unsubscribedToast"));
      },
      onError: (_error, _vars, context) => {
        if (context?.previous) queryClient.setQueryData(userQueryKey, context.previous);
        showToast(t("profile.public.subscriptionFailed"), { tone: "error" });
      },
      onSettled: invalidate,
    },
  });

  return {
    toggle: (currentlyFollowing) => {
      if (currentlyFollowing) {
        unsubscribe.mutate({ organizerId });
      } else {
        subscribe.mutate({ organizerId });
      }
    },
    isPending: subscribe.isPending || unsubscribe.isPending,
  };
}
