"use client";

import { type Role } from "@/lib/constants/roles";
import { useAuthStore } from "@/store/auth-store";

interface RoleGuardProps {
  allow: Role[];
  fallback?: React.ReactNode;
  children: React.ReactNode;
}

/**
 * Hides children unless the current user's role is in `allow`. Use it for UI
 * affordances only — the backend must enforce the same rule.
 */
export function RoleGuard({ allow, fallback = null, children }: RoleGuardProps) {
  const role = useAuthStore((s) => s.user?.role);
  if (!role || !allow.includes(role)) return <>{fallback}</>;
  return <>{children}</>;
}
