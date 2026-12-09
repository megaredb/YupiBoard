import { createFileRoute } from "@tanstack/react-router";
import { bannedSearchSchema } from "@/features/auth";
import { BannedPage } from "@/features/auth/pages/banned-page";

export const Route = createFileRoute("/banned")({
  validateSearch: bannedSearchSchema,
  staticData: {
    allowsIncompleteProfile: true,
    layout: "standalone",
    titleKey: "auth.banned.pageTitle",
  },
  component: BannedPage,
});
