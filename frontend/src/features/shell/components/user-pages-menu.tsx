import { Link, useMatchRoute } from "@tanstack/react-router";
import { ChevronDown } from "lucide-react";
import { useTranslation } from "react-i18next";
import { cn } from "@/shared/lib/cn";
import { DropdownMenu } from "@/shared/ui/dropdown-menu";
import type { NavItem } from "@/features/shell/lib/nav-items";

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
          "flex h-11 cursor-pointer items-center gap-1 rounded-lg text-sm font-medium whitespace-nowrap transition-colors data-popup-open:text-foreground",
          isActive ? "text-primary" : "text-muted-foreground hover:text-foreground",
        )}
      >
        {t("shell.nav.userPages")}
        <ChevronDown aria-hidden className="size-4" />
      </DropdownMenu.Trigger>
      <DropdownMenu.Content align="start">
        {items.map((item) => (
          <DropdownMenu.Item key={item.to} render={<Link to={item.to} />}>
            {t(item.labelKey)}
          </DropdownMenu.Item>
        ))}
      </DropdownMenu.Content>
    </DropdownMenu>
  );
}
