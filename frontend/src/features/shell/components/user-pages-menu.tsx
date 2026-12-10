import { Link, useMatchRoute } from "@tanstack/react-router";
import { ChevronDown } from "lucide-react";
import { useTranslation } from "react-i18next";
import { cn } from "@/shared/lib/cn";
import { DropdownMenu } from "@/shared/ui/dropdown-menu";
import type { NavItem } from "@/features/shell/lib/nav-items";
import {
  NAV_LINK_ACTIVE_CLASS,
  NAV_LINK_BASE_CLASS,
  NAV_LINK_INACTIVE_CLASS,
} from "@/features/shell/lib/nav-link-classes";

interface UserPagesMenuProps {
  items: readonly NavItem[];
}

export function UserPagesMenu({ items }: UserPagesMenuProps) {
  const { t } = useTranslation();
  const matchRoute = useMatchRoute();
  const isActive = items.some((item) => Boolean(matchRoute({ to: item.to, fuzzy: true })));

  return (
    <DropdownMenu>
      <DropdownMenu.Trigger
        className={cn(
          NAV_LINK_BASE_CLASS,
          "gap-1 pr-2.5",
          isActive ? NAV_LINK_ACTIVE_CLASS : NAV_LINK_INACTIVE_CLASS,
        )}
      >
        {t("shell.nav.userPages")}
        <ChevronDown aria-hidden className="size-4" />
      </DropdownMenu.Trigger>
      <DropdownMenu.Content align="start">
        {items.map(({ to, labelKey, icon: Icon }) => (
          <DropdownMenu.Item key={to} render={<Link to={to} />}>
            <Icon aria-hidden />
            {t(labelKey)}
          </DropdownMenu.Item>
        ))}
      </DropdownMenu.Content>
    </DropdownMenu>
  );
}
