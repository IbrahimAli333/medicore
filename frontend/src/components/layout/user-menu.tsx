"use client";

import { KeyRound, LogOut, Settings, UserCog } from "lucide-react";
import Link from "next/link";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { routes } from "@/config/routes";
import { type Role } from "@/lib/constants/roles";
import { initials } from "@/lib/utils/format";
import { type TranslationKey, useI18n } from "@/i18n";

interface UserMenuProps {
  name: string;
  email: string;
  role: Role;
  onSignOut?: () => void;
}

export function UserMenu({ name, email, role, onSignOut }: UserMenuProps) {
  const { t } = useI18n();
  const roleKey = `role.${role}` as TranslationKey;

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          className="h-9 gap-2 px-2"
          aria-label={t("layout.openUserMenu")}
        >
          <Avatar className="h-7 w-7">
            <AvatarFallback className="bg-primary/15 text-primary">
              {initials(name)}
            </AvatarFallback>
          </Avatar>
          <span className="hidden text-left leading-tight sm:flex sm:flex-col">
            <span className="text-sm font-medium">{name}</span>
            <span className="text-[11px] text-muted-foreground">
              {t(roleKey)}
            </span>
          </span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <DropdownMenuLabel>
          <div className="flex flex-col">
            <span className="text-sm font-medium text-foreground">{name}</span>
            <span className="truncate text-xs text-muted-foreground">
              {email}
            </span>
          </div>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href={routes.settings}>
            <UserCog className="h-4 w-4" /> {t("userMenu.account")}
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <Link href={routes.settings}>
            <Settings className="h-4 w-4" /> {t("userMenu.preferences")}
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <Link href={routes.changePassword}>
            <KeyRound className="h-4 w-4" /> {t("userMenu.changePassword")}
          </Link>
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          onSelect={onSignOut}
          className="text-destructive focus:text-destructive"
        >
          <LogOut className="h-4 w-4" /> {t("userMenu.signOut")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
