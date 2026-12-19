import type { MouseEvent, ReactNode } from "react";
import { openExternalUrl } from "@/shared/platform/external-link";

interface ExternalLinkProps {
  href: string;
  className?: string;
  children: ReactNode;
}

export function ExternalLink({ href, className, children }: ExternalLinkProps) {
  const handleOpen = (clickEvent: MouseEvent<HTMLAnchorElement>) => {
    clickEvent.preventDefault();
    openExternalUrl(href);
  };

  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      onClick={handleOpen}
      className={className}
    >
      {children}
    </a>
  );
}
