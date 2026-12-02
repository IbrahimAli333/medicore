"use client";

import { Menu, Search } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { Sidebar } from "@/components/layout/sidebar";
import { NotificationCenter } from "@/components/notifications/notification-center";
import { type Role } from "@/lib/constants/roles";
import { type StaffAccessProfile } from "@/config/operating-profile";
import { useI18n } from "@/i18n";

import { HospitalSwitcher } from "./hospital-switcher";
import { LanguageSwitcher } from "./language-switcher";
import { UserMenu } from "./user-menu";

interface TopbarProps {
  user: { name: string; email: string; role: Role };
  onSignOut?: () => void;
  access?: StaffAccessProfile | null;
}

export function Topbar({ user, onSignOut, access }: TopbarProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { t } = useI18n();

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-border bg-background/80 px-4 backdrop-blur-md sm:px-6">
      <Button
        variant="ghost"
        size="icon"
        className="lg:hidden"
        onClick={() => setMobileOpen(true)}
        aria-label={t("layout.openNavigation")}
      >
        <Menu className="h-5 w-5" />
      </Button>

      <HospitalSwitcher />

      <Separator orientation="vertical" className="hidden h-6 md:block" />

      <div className="relative hidden flex-1 max-w-md md:flex">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          placeholder={t("search.placeholder")}
          className="pl-9"
          aria-label={t("search.aria")}
        />
        <kbd className="pointer-events-none absolute right-2 top-1/2 hidden -translate-y-1/2 rounded border border-border bg-muted px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground sm:inline-block">
          ⌘K
        </kbd>
      </div>

      <div className="ml-auto flex items-center gap-1">
        <LanguageSwitcher />
        <NotificationCenter />
        <Separator orientation="vertical" className="mx-1 h-6" />
        <UserMenu
          name={user.name}
          email={user.email}
          role={user.role}
          onSignOut={onSignOut}
        />
      </div>

      <Dialog open={mobileOpen} onOpenChange={setMobileOpen}>
        <DialogContent className="max-w-xs p-0 sm:rounded-none">
          <DialogHeader className="sr-only">
            <DialogTitle>{t("nav.overview")}</DialogTitle>
            <DialogDescription>{t("nav.dashboard")}</DialogDescription>
          </DialogHeader>
          <Sidebar
            role={user.role}
            access={access}
            className="h-[80vh]"
            onNavigate={() => setMobileOpen(false)}
          />
        </DialogContent>
      </Dialog>
    </header>
  );
}
