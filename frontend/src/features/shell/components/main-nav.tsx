import { Link } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { UserPagesMenu } from "@/features/shell/components/user-pages-menu";
import { useNavGroups } from "@/features/shell/hooks/use-nav-items";

const ACTIVE_LINK = { className: "text-primary" };
const INACTIVE_LINK = { className: "text-muted-foreground hover:text-foreground" };

export function MainNav() {
  const { t } = useTranslation();
  const { primary, grouped } = useNavGroups();

  return (
    <nav
      aria-label={t("shell.nav.label")}
      className="ml-3 hidden items-center gap-3 min-[48rem]:flex desktop:ml-6 desktop:gap-4 xl:gap-6"
    >
      {primary.map((item) => (
        <Link
          key={item.to}
          to={item.to}
          activeProps={ACTIVE_LINK}
          inactiveProps={INACTIVE_LINK}
          className="flex h-11 items-center text-sm font-medium whitespace-nowrap transition-colors"
        >
          {t(item.labelKey)}
        </Link>
      ))}
      {grouped.length > 0 && <UserPagesMenu items={grouped} />}
    </nav>
  );
}
