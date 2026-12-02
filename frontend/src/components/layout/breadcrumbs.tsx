"use client";

import { ChevronRight } from "lucide-react";
import Link from "next/link";

import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";

export interface Crumb {
  label: string;
  href?: string;
}

export function Breadcrumbs({
  items,
  className,
}: {
  items: Crumb[];
  className?: string;
}) {
  const { t } = useI18n();

  return (
    <nav
      aria-label={t("layout.breadcrumb")}
      className={cn(
        "flex flex-wrap items-center gap-1 text-xs text-muted-foreground",
        className,
      )}
    >
      {items.map((crumb, i) => {
        const isLast = i === items.length - 1;
        return (
          <span key={`${crumb.label}-${i}`} className="flex items-center gap-1">
            {crumb.href && !isLast ? (
              <Link
                href={crumb.href}
                className="hover:text-foreground transition-colors"
              >
                {crumb.label}
              </Link>
            ) : (
              <span className={cn(isLast && "text-foreground")}>
                {crumb.label}
              </span>
            )}
            {!isLast ? <ChevronRight className="h-3 w-3 opacity-60" /> : null}
          </span>
        );
      })}
    </nav>
  );
}
