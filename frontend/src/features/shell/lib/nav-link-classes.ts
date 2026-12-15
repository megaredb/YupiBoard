/** Header nav pills; split so `Link` can apply the active and inactive parts through its props. */
export const NAV_LINK_BASE_CLASS =
  "touch-hitbox relative inline-flex h-9 cursor-pointer items-center gap-2 rounded-full px-2.5 text-sm desktop:px-3.5 font-medium whitespace-nowrap transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50 [&_svg]:size-4 [&_svg]:shrink-0";

export const NAV_LINK_ACTIVE_CLASS = "bg-primary/15 text-primary";

export const NAV_LINK_INACTIVE_CLASS =
  "text-muted-foreground hover:bg-muted hover:text-foreground data-popup-open:bg-muted data-popup-open:text-foreground";
