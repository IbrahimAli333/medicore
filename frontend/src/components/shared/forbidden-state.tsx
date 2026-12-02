"use client";

import { Lock, ShieldAlert } from "lucide-react";
import Link from "next/link";

import { RoleBadge } from "@/components/users/role-badge";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/i18n";
import { defaultLanding } from "@/lib/auth/role-profiles";
import { useAuthStore } from "@/store/auth-store";

/**
 * Standardized 403 page. Surfaces:
 *  - The current user's role (so they can sanity-check whether they're signed
 *    in as the right account before paging an admin).
 *  - A "Go to my workspace" button that routes to the role's default landing
 *    — receptionists end up at /reception, lab techs at /laboratory, etc.
 *  - A reminder that audit logs capture access attempts.
 *
 * Use directly for whole pages, or via <CapabilityGate> for action-level gating.
 */
export function ForbiddenState() {
  const { t } = useI18n();
  const role = useAuthStore((state) => state.user?.role);
  const landing = defaultLanding(role);

  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <div className="max-w-md text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full border border-warning/40 bg-warning/10">
          <ShieldAlert className="h-5 w-5 text-warning" />
        </div>
        <h1 className="text-xl font-semibold">{t("forbidden.title")}</h1>
        <p className="mt-2 text-sm text-muted-foreground">{t("forbidden.description")}</p>
        {role ? (
          <div className="mt-3 inline-flex items-center gap-2 rounded-full border border-border bg-surface-elevated px-3 py-1 text-xs">
            <Lock className="h-3 w-3 text-muted-foreground" />
            <RoleBadge role={role} />
          </div>
        ) : null}
        <p className="mt-3 text-xs text-muted-foreground">{t("forbidden.contact")}</p>
        <Button asChild className="mt-5">
          <Link href={landing}>{t("forbidden.action")}</Link>
        </Button>
      </div>
    </div>
  );
}
