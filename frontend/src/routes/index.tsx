import { createFileRoute, redirect } from "@tanstack/react-router";
import { getCachedCurrentUser, getHomePath } from "@/features/auth";

// `/` is the start page (RT-5): the catalog, or the moderation queue for administrators. The root
// route has already loaded the current user.
export const Route = createFileRoute("/")({
  beforeLoad: ({ context }) => {
    throw redirect({ to: getHomePath(getCachedCurrentUser(context.queryClient)), replace: true });
  },
});
