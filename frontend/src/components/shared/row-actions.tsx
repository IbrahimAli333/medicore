"use client";

import { MoreHorizontal, type LucideIcon } from "lucide-react";
import * as React from "react";

import { Button } from "@/components/ui/button";
import { useI18n } from "@/i18n";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils/cn";

export interface RowAction {
  id: string;
  label: string;
  icon?: LucideIcon;
  onSelect?: () => void;
  href?: string;
  destructive?: boolean;
  disabled?: boolean;
  /** Optional inline shortcut label, e.g. "⌘E". */
  shortcut?: string;
}

interface RowActionsProps {
  label?: string;
  actions: (RowAction | "separator")[];
  align?: "start" | "end";
  buttonSize?: "icon" | "sm";
}

/**
 * Standard kebab-menu used in table rows and detail headers. Pass actions
 * declaratively; the menu handles keyboard, focus, and a11y.
 */
export function RowActions({
  label,
  actions,
  align = "end",
  buttonSize = "icon",
}: RowActionsProps) {
  const { t } = useI18n();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size={buttonSize}
          className="h-8 w-8"
          aria-label={t("common.openActions")}
          onClick={(e) => e.stopPropagation()}
        >
          <MoreHorizontal className="h-4 w-4" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align={align} className="min-w-[10rem]">
        {label ? (
          <>
            <DropdownMenuLabel>{label}</DropdownMenuLabel>
            <DropdownMenuSeparator />
          </>
        ) : null}
        {actions.map((a, i) => {
          if (a === "separator") {
            return <DropdownMenuSeparator key={`sep-${i}`} />;
          }
          const Icon = a.icon;
          const item = (
            <DropdownMenuItem
              key={a.id}
              onSelect={a.onSelect}
              disabled={a.disabled}
              className={cn(
                a.destructive && "text-destructive focus:text-destructive",
              )}
            >
              {Icon ? <Icon className="h-4 w-4" /> : null}
              <span className="flex-1">{a.label}</span>
              {a.shortcut ? (
                <span className="ml-2 text-[10px] font-mono text-muted-foreground">
                  {a.shortcut}
                </span>
              ) : null}
            </DropdownMenuItem>
          );

          if (a.href) {
            // We don't use next/link here — DropdownMenuItem already handles
            // keyboard. Wrap with an <a> for fallback; routing via onSelect
            // is preferred at the call site.
            return (
              <a
                key={a.id}
                href={a.href}
                onClick={(e) => e.stopPropagation()}
                className="contents"
              >
                {item}
              </a>
            );
          }
          return item;
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
