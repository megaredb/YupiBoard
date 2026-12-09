import { getRouteApi, Link } from "@tanstack/react-router";
import { X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { cn } from "@/shared/lib/cn";
import { buttonVariants } from "@/shared/ui/button-variants";

const route = getRouteApi("/banned");
const DEFAULT_BAN_DAYS = 30;

export function BannedPage() {
  const { t } = useTranslation();
  const { source } = route.useSearch();
  const isSessionEnded = source === "session";

  return (
    <div className="flex min-h-dvh items-center justify-center bg-background px-4 py-12">
      <div className="w-full max-w-md rounded-2xl border border-border bg-card px-8 py-12 text-center shadow-sm">
        <div className="mx-auto flex size-14 items-center justify-center rounded-full bg-red-500/15 text-red-600 dark:bg-red-500/20 dark:text-red-400">
          <X className="size-6 stroke-[2.25]" aria-hidden="true" />
        </div>

        <h1 className="mt-6 text-xl font-bold text-foreground">{t("auth.banned.title")}</h1>

        <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
          {isSessionEnded
            ? t("auth.banned.sessionDescriptionPrefix")
            : t("auth.banned.loginDescriptionPrefix")}{" "}
          <span className="font-semibold text-primary">{DEFAULT_BAN_DAYS}</span>{" "}
          {t("auth.banned.descriptionSuffix")}
        </p>

        <div className="mt-7">
          <Link
            to="/login"
            className={cn(
              buttonVariants({ variant: "outline" }),
              "rounded-xl border-border bg-card px-6 text-primary hover:bg-muted/60 hover:text-primary",
            )}
          >
            {t("auth.banned.switchAccount")}
          </Link>
        </div>
      </div>
    </div>
  );
}
