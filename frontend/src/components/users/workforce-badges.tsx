import { AlertTriangle, Building2, Globe } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { LOCALE_LABELS, type Locale } from "@/i18n";
import { ROLE_PROFILES } from "@/lib/auth/role-profiles";
import { type Role } from "@/lib/constants/roles";
import { cn } from "@/lib/utils/cn";

/**
 * Department chip. Used inline next to role badges in the workforce table so a
 * scanner can quickly tell a "Nurse · ICU" from a "Nurse · Cardiology".
 */
export function DepartmentChip({
  department,
  className,
}: {
  department?: string | null;
  className?: string;
}) {
  if (!department) {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1 rounded-md border border-dashed border-border bg-surface px-1.5 py-0.5 text-[10px] uppercase tracking-widest text-muted-foreground",
          className,
        )}
      >
        Unassigned
      </span>
    );
  }
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border border-border bg-surface px-1.5 py-0.5 text-[10px] uppercase tracking-widest text-foreground",
        className,
      )}
      title={department}
    >
      <Building2 className="h-3 w-3 opacity-70" />
      {department}
    </span>
  );
}

/**
 * Risk-tier chip — surfaces "elevated" warnings on user-detail pages so the
 * admin reviewing the account knows to apply extra scrutiny.
 */
export function RiskBadge({ role }: { role: Role }) {
  const profile = ROLE_PROFILES[role];
  if (!profile || profile.risk === "operational") return null;
  if (profile.risk === "elevated") {
    return (
      <Badge
        variant="destructive"
        className="border-destructive/60 ring-1 ring-destructive/30"
      >
        <AlertTriangle className="h-3 w-3" /> Elevated
      </Badge>
    );
  }
  return (
    <Badge variant="warning">
      <AlertTriangle className="h-3 w-3" /> Clinical
    </Badge>
  );
}

/**
 * Language preference chip. Lets the workforce admin see a user's UI language
 * choice at a glance — useful when assigning bilingual front-desk staff to
 * specific reception lanes.
 */
export function LanguageChip({
  locale,
  className,
}: {
  locale?: Locale | null;
  className?: string;
}) {
  if (!locale) {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1 rounded-md border border-dashed border-border bg-surface px-1.5 py-0.5 text-[10px] uppercase tracking-widest text-muted-foreground",
          className,
        )}
        title="No language preference set"
      >
        <Globe className="h-3 w-3" />
        Auto
      </span>
    );
  }
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border border-border bg-surface px-1.5 py-0.5 text-[10px] uppercase tracking-widest text-foreground",
        className,
      )}
      title={LOCALE_LABELS[locale]}
    >
      <Globe className="h-3 w-3 opacity-70" />
      {LOCALE_LABELS[locale]}
    </span>
  );
}
