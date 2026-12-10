import { createFileRoute } from "@tanstack/react-router";
import { confirmEmailChangeToken, tokenSearchSchema } from "@/features/auth";
import { ConfirmEmailChangePage } from "@/features/auth/pages/confirm-email-change-page";

export const Route = createFileRoute("/confirm-email-change")({
  validateSearch: tokenSearchSchema,
  loaderDeps: ({ search }) => ({ token: search.token }),
  loader: ({ context, deps }) => confirmEmailChangeToken(context.queryClient, deps.token),
  // The token is single-use: never re-run the confirmation for the same URL.
  staleTime: Number.POSITIVE_INFINITY,
  staticData: {
    allowsIncompleteProfile: true,
    layout: "standalone",
    titleKey: "auth.confirmEmailChange.pageTitle",
  },
  component: ConfirmEmailChangePage,
});
