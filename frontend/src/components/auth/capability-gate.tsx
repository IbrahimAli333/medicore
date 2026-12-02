"use client";

import * as React from "react";

import { ForbiddenState } from "@/components/shared/forbidden-state";
import { type Capability, hasCapability } from "@/lib/auth/permissions";
import { useAuthStore } from "@/store/auth-store";

interface CapabilityGateProps {
  /** Either a single capability or a list — all must be granted. */
  capability: Capability | Capability[];
  children: React.ReactNode;
  /**
   * What to render when the user lacks the capability. Three behaviors:
   *   "forbidden" (default) — render <ForbiddenState />, suitable for whole pages.
   *   "hide"                — render null, suitable for inline buttons/actions.
   *   <ReactNode>           — render the provided fallback.
   */
  fallback?: "forbidden" | "hide" | React.ReactNode;
}

/**
 * Capability gate. The handoff (§1 line 5) is explicit that gating in the UI
 * is for *hiding affordances*, never for enforcing access — that's still the
 * backend's job. This component centralizes the "render this only when the
 * user has X capability" pattern so it stays consistent across the app.
 *
 * Use cases:
 *   <CapabilityGate capability="PATIENTS_MANAGE">      → page guard
 *     <PatientEditForm />
 *   </CapabilityGate>
 *
 *   <CapabilityGate capability="VISITS_DISCHARGE" fallback="hide">  → action guard
 *     <Button>Discharge</Button>
 *   </CapabilityGate>
 */
export function CapabilityGate({
  capability,
  children,
  fallback = "forbidden",
}: CapabilityGateProps) {
  const role = useAuthStore((state) => state.user?.role);
  const required = Array.isArray(capability) ? capability : [capability];
  const granted = required.every((cap) => hasCapability(role, cap));

  if (granted) return <>{children}</>;
  if (fallback === "hide") return null;
  if (fallback === "forbidden") return <ForbiddenState />;
  return <>{fallback}</>;
}

/**
 * Hook variant for cases where the call site needs to branch on the boolean
 * rather than render a tree.
 */
export function useHasCapability(capability: Capability | Capability[]) {
  const role = useAuthStore((state) => state.user?.role);
  const required = Array.isArray(capability) ? capability : [capability];
  return required.every((cap) => hasCapability(role, cap));
}
