"use client";

import Link from "next/link";

import { routes } from "@/config/routes";
import { siteConfig } from "@/config/site";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";

interface LogoProps {
  collapsed?: boolean;
  className?: string;
}

export function Logo({ collapsed, className }: LogoProps) {
  const { t } = useI18n();

  return (
    <Link
      href={routes.dashboard}
      className={cn(
        "group flex items-center gap-2.5 px-1 text-foreground",
        className,
      )}
    >
      <span className="relative inline-flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-primary to-primary/60 text-primary-foreground shadow-sm">
        <svg
          viewBox="0 0 20 20"
          aria-hidden
          className="h-4 w-4"
          fill="currentColor"
        >
          <path d="M8.5 2.5a1 1 0 0 1 1-1h1a1 1 0 0 1 1 1V7h4.5a1 1 0 0 1 1 1v1a1 1 0 0 1-1 1H11.5v4.5a1 1 0 0 1-1 1h-1a1 1 0 0 1-1-1V10H4a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1h4.5V2.5Z" />
        </svg>
      </span>
      {!collapsed ? (
        <span className="flex flex-col leading-tight">
          <span className="text-sm font-semibold tracking-tight">
            {siteConfig.shortName}
          </span>
          <span className="text-[10px] font-medium uppercase tracking-widest text-muted-foreground">
            {t("layout.logoSubtitle")}
          </span>
        </span>
      ) : null}
    </Link>
  );
}
