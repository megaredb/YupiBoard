import { useCurrentUser } from "@/features/auth";
import { NAV_ITEMS, type NavItem } from "@/features/shell/lib/nav-items";

interface NavGroups {
  /** Links shown directly in the header. */
  primary: readonly NavItem[];
  /** Everyday user pages; administrators reach them from one expandable menu. */
  grouped: readonly NavItem[];
}

/** Guests only see the pages they can open without signing in; moderation is for admins. */
export function useNavGroups(): NavGroups {
  const user = useCurrentUser();
  if (!user) return { primary: NAV_ITEMS.filter((item) => !item.isMemberOnly), grouped: [] };
  if (!user.is_superuser) {
    return { primary: NAV_ITEMS.filter((item) => !item.isAdminOnly), grouped: [] };
  }
  return {
    primary: NAV_ITEMS.filter((item) => item.isAdminOnly),
    grouped: NAV_ITEMS.filter((item) => !item.isAdminOnly),
  };
}
