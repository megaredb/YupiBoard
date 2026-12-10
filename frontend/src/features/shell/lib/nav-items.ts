import {
  CalendarCheck,
  Compass,
  Flag,
  Heart,
  ReceiptText,
  ScrollText,
  ShieldCheck,
  UserRound,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import type { TranslationKey } from "@/shared/i18n/translation-key";

export const NAV_ITEMS = [
  {
    to: "/events",
    labelKey: "shell.nav.events",
    icon: Compass,
    isMemberOnly: false,
    isAdminOnly: false,
  },
  {
    to: "/my-events",
    labelKey: "shell.nav.myEvents",
    icon: CalendarCheck,
    isMemberOnly: true,
    isAdminOnly: false,
  },
  {
    to: "/my-bookings",
    labelKey: "shell.nav.myBookings",
    icon: ReceiptText,
    isMemberOnly: true,
    isAdminOnly: false,
  },
  {
    to: "/favorites",
    labelKey: "shell.nav.favorites",
    icon: Heart,
    isMemberOnly: true,
    isAdminOnly: false,
  },
  {
    to: "/moderation",
    labelKey: "shell.nav.moderation",
    icon: ShieldCheck,
    isMemberOnly: true,
    isAdminOnly: true,
  },
  {
    to: "/reports",
    labelKey: "shell.nav.reports",
    icon: Flag,
    isMemberOnly: true,
    isAdminOnly: true,
  },
  {
    to: "/maintenance",
    labelKey: "shell.nav.maintenance",
    icon: Wrench,
    isMemberOnly: true,
    isAdminOnly: true,
  },
  {
    to: "/audit-log",
    labelKey: "shell.nav.auditLog",
    icon: ScrollText,
    isMemberOnly: true,
    isAdminOnly: true,
  },
] as const satisfies readonly {
  to: string;
  labelKey: TranslationKey;
  icon: LucideIcon;
  isMemberOnly: boolean;
  isAdminOnly: boolean;
}[];

export type NavItem = (typeof NAV_ITEMS)[number];

/** Phone bottom tabs (short labels: four share a 320 px row); Favorites lives in Profile there. */
export const TAB_BAR_ITEMS = [
  { to: "/events", labelKey: "shell.tabs.events", icon: Compass },
  { to: "/my-events", labelKey: "shell.tabs.myEvents", icon: CalendarCheck },
  { to: "/my-bookings", labelKey: "shell.tabs.myBookings", icon: ReceiptText },
  { to: "/profile", labelKey: "shell.tabs.profile", icon: UserRound },
] as const satisfies readonly { to: string; labelKey: TranslationKey; icon: LucideIcon }[];
