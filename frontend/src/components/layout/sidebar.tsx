"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { type NavSection, filterNavForRole, navigation } from "@/lib/constants/navigation";
import { type Role } from "@/lib/constants/roles";
import { type StaffAccessProfile } from "@/config/operating-profile";
import { cn } from "@/lib/utils/cn";
import { useI18n } from "@/i18n";

import { Logo } from "./logo";

interface SidebarProps {
  role?: Role | null;
  className?: string;
  onNavigate?: () => void;
  access?: StaffAccessProfile | null;
}

export function Sidebar({ role, className, onNavigate, access }: SidebarProps) {
  const pathname = usePathname();
  const { t } = useI18n();
  const sections: NavSection[] = filterNavForRole(navigation, role, access);

  return (
    <aside
      className={cn(
        "flex h-full w-64 shrink-0 flex-col border-r border-border bg-surface",
        className,
      )}
    >
      <div className="flex h-14 items-center px-4">
        <Logo />
      </div>
      <Separator />
      <nav className="flex-1 overflow-y-auto px-3 py-4">
        {sections.map((section, idx) => (
          <div key={section.label} className={cn(idx > 0 && "mt-4")}>
            <p className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
              {section.labelKey ? t(section.labelKey) : section.label}
            </p>
            <ul className="flex flex-col gap-0.5">
              {section.items.map((item) => {
                const Icon = item.icon;
                const active =
                  pathname === item.href ||
                  (item.href !== "/" && pathname.startsWith(`${item.href}/`));
                return (
                  <li key={item.id ?? item.href}>
                    <Link
                      href={item.href}
                      onClick={onNavigate}
                      className={cn(
                        "group flex items-center gap-3 rounded-md px-2 py-1.5 text-sm font-medium transition-colors",
                        active
                          ? "bg-primary/10 text-primary"
                          : "text-muted-foreground hover:bg-accent hover:text-foreground",
                      )}
                    >
                      <Icon
                        className={cn(
                          "h-4 w-4 shrink-0",
                          active
                            ? "text-primary"
                            : "text-muted-foreground group-hover:text-foreground",
                        )}
                      />
                      <span className="flex-1 truncate">{item.labelKey ? t(item.labelKey) : item.label}</span>
                      {item.badge ? (
                        <Badge variant="muted" className="h-5 px-1.5 text-[10px]">
                          {item.badgeKey ? t(item.badgeKey) : item.badge}
                        </Badge>
                      ) : null}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>
      <Separator />
      <div className="px-4 py-3 text-[11px] text-muted-foreground">
        <p>{t("app.compliance")}</p>
        <p className="font-mono">
          {t("app.versionPrefix")}
          {process.env.NEXT_PUBLIC_APP_ENV ?? "dev"}
        </p>
      </div>
    </aside>
  );
}
