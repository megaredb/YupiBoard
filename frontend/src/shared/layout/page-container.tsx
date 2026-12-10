import type { ReactNode } from "react";
import { cn } from "@/shared/lib/cn";

interface PageContainerProps {
  children: ReactNode;
  size?: "narrow" | "text" | "default" | "wide";
  className?: string;
}

/** `text` keeps long reading at a comfortable line length; the others grow on large monitors. */
const maxWidth = {
  narrow: "max-w-2xl",
  text: "max-w-3xl",
  default: "max-w-5xl 2xl:max-w-6xl",
  wide: "max-w-7xl 2xl:max-w-(--page-wide-width)",
} as const;

export function PageContainer({ children, size = "default", className }: PageContainerProps) {
  return (
    <div
      className={cn("mx-auto w-full px-4 py-6 sm:px-6 desktop:px-10", maxWidth[size], className)}
    >
      {children}
    </div>
  );
}
