import { Outlet } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { AppToaster } from "@/shared/components/app-toaster";
import { OfflineBanner } from "@/shared/components/offline-banner";
import { Footer } from "@/shared/layout/footer";
import { cn } from "@/shared/lib/cn";
import { EmailVerificationBanner, TermsReacceptModal, useCurrentUser } from "@/features/auth";
import { MaintenanceBanner } from "@/features/maintenance";
import { usePushRegistration } from "@/features/notifications";
import { AppHeader } from "@/features/shell/components/app-header";
import { MobileTabBar } from "@/features/shell/components/mobile-tab-bar";
import { useDocumentTitle } from "@/features/shell/hooks/use-document-title";
import { useRouteStaticData } from "@/features/shell/hooks/use-route-static-data";

export function AppLayout() {
  const { t } = useTranslation();
  const user = useCurrentUser();
  const { layout, titleKey } = useRouteStaticData();
  useDocumentTitle(titleKey);
  // Here, not in the header: standalone pages have no header, and pushes are app-wide.
  usePushRegistration();
  const hasChrome = layout !== "standalone";
  // Immersive pages bring their own phone bottom bar (e.g. booking on the event page).
  const hasTabBar = user !== null && layout === "default";

  return (
    <div
      className={cn(
        "flex min-h-dvh flex-col bg-background text-foreground",
        hasTabBar && "max-[48rem]:with-tab-bar",
        // A fixed phone action bar (booking on the event page) reserves its own space.
        "max-desktop:has-data-[slot=action-bar]:with-action-bar",
      )}
    >
      {hasChrome && (
        <AppHeader className={layout === "immersive" ? "max-desktop:hidden" : undefined} />
      )}
      {/* Immersive pages have no phone header, so the status bar gets its own backing. Banners and
          the page's sticky top bar start below it and need no safe-area padding of their own. */}
      {layout === "immersive" && (
        <div aria-hidden className="sticky top-0 z-30 h-safe-top bg-background desktop:hidden" />
      )}
      <OfflineBanner />
      <MaintenanceBanner />
      <EmailVerificationBanner />
      <main className="w-full flex-1 pb-bottom-bar">
        <Outlet />
      </main>
      {hasChrome && <Footer className="max-desktop:hidden" copyright={t("shell.copyright")} />}
      {hasTabBar && <MobileTabBar />}
      <TermsReacceptModal />
      <AppToaster />
    </div>
  );
}
