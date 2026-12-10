import { Link } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { UserPagesMenu } from "@/features/shell/components/user-pages-menu";
import { useNavGroups } from "@/features/shell/hooks/use-nav-items";
import {
  NAV_LINK_ACTIVE_CLASS,
  NAV_LINK_BASE_CLASS,
  NAV_LINK_INACTIVE_CLASS,
} from "@/features/shell/lib/nav-link-classes";

const ACTIVE_LINK = { className: NAV_LINK_ACTIVE_CLASS };
const INACTIVE_LINK = { className: NAV_LINK_INACTIVE_CLASS };

export function MainNav() {
  const { t } = useTranslation();
  const { primary, grouped } = useNavGroups();

  return (
    <nav
      aria-label={t("shell.nav.label")}
      className="ml-2 hidden items-center gap-0.5 min-[48rem]:flex desktop:ml-4 desktop:gap-1"
    >
      {primary.map(({ to, labelKey, icon: Icon }) => (
        <Link
          key={to}
          to={to}
          activeProps={ACTIVE_LINK}
          inactiveProps={INACTIVE_LINK}
          className={NAV_LINK_BASE_CLASS}
        >
          {/* Icons only where the row has room for them next to the labels. */}
          <Icon aria-hidden className="max-xl:hidden" />
          {t(labelKey)}
        </Link>
      ))}
      {grouped.length > 0 && <UserPagesMenu items={grouped} />}
    </nav>
  );
}
