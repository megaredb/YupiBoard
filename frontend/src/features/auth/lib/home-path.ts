import type { UserRead } from "@/shared/api/generated/model";

/** Where the app starts: administrators work from the moderation queue, everybody else browses events. */
export function getHomePath(user: Pick<UserRead, "is_superuser"> | null | undefined) {
  return user?.is_superuser ? ("/moderation" as const) : ("/events" as const);
}
