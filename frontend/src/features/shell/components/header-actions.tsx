import { Link } from "@tanstack/react-router";
import { Flag, Plus, ScrollText, ShieldCheck, Wrench } from "lucide-react";
import { useTranslation } from "react-i18next";
import { buttonVariants } from "@/shared/ui/button-variants";
import { useCurrentUser, useLogout } from "@/features/auth";
import { NotificationBell } from "@/features/notifications";
import { LanguageToggle } from "@/features/shell/components/language-toggle";
import { ThemeToggle } from "@/features/shell/components/theme-toggle";
import { UserMenu } from "@/features/shell/components/user-menu";

/** Until the header is wide enough for the admin nav links (xl), admin pages get icon links. */
const ADMIN_ICON_LINKS = [
  { to: "/moderation", labelKey: "shell.nav.moderation", icon: ShieldCheck },
  { to: "/reports", labelKey: "shell.nav.reports", icon: Flag },
  { to: "/maintenance", labelKey: "shell.nav.maintenance", icon: Wrench },
  { to: "/audit-log", labelKey: "shell.nav.auditLog", icon: ScrollText },
] as const;

const ACTIVE_ICON_LINK = { className: "bg-primary/15 text-primary" };
const INACTIVE_ICON_LINK = {
  className: "text-muted-foreground hover:bg-muted hover:text-foreground",
};

/**
 * Right side of the header. Signed-in users reach these actions from the Profile tab on phones,
 * so the phone header shows only the logo and notifications; guests keep the sign-in links everywhere.
 */
export function HeaderActions() {
  const { t } = useTranslation();
  const user = useCurrentUser();
  const { logout } = useLogout();

  if (user) {
    return (
      <div className="ml-auto flex items-center gap-1.5 sm:gap-2 desktop:gap-3">
        <div className="max-[48rem]:hidden">
          {/* Icon-only until xl: with the full nav the label would push the header off-screen. */}
          <Link
            to="/events/new"
            className={buttonVariants({ size: "lg", className: "px-2.5 xl:px-4" })}
          >
            <Plus aria-hidden />
            <span className="max-xl:sr-only">{t("shell.createEvent")}</span>
          </Link>
        </div>
        {/* On phones both live in the Profile tab; the header keeps room for admin links. */}
        <div className="flex items-center gap-1.5 max-[48rem]:hidden sm:gap-2 desktop:gap-3">
          <LanguageToggle />
          <ThemeToggle />
        </div>
        {user.is_superuser &&
          ADMIN_ICON_LINKS.map(({ to, labelKey, icon: Icon }) => (
            <Link
              key={to}
              to={to}
              aria-label={t(labelKey)}
              title={t(labelKey)}
              activeProps={ACTIVE_ICON_LINK}
              inactiveProps={INACTIVE_ICON_LINK}
              className="inline-flex size-9 items-center justify-center rounded-xl transition-colors xl:hidden"
            >
              <Icon aria-hidden className="size-5" />
            </Link>
          ))}
        <NotificationBell />
        <div className="max-[48rem]:hidden">
          <UserMenu user={user} onLogout={logout} />
        </div>
      </div>
    );
  }

  return (
    <div className="ml-auto flex items-center gap-1 sm:gap-3">
      <LanguageToggle />
      <ThemeToggle />
      <Link to="/login" className={buttonVariants({ variant: "ghost", size: "lg" })}>
        {t("shell.login")}
      </Link>
      <Link to="/register" className={buttonVariants({ size: "lg", className: "rounded-xl px-5" })}>
        {t("shell.register")}
      </Link>
    </div>
  );
}
