"use client";

import { AlertTriangle, CheckCircle2, ShieldCheck } from "lucide-react";

import {
  MedicationWarningBadge,
  WARNING_TYPE_LABELS,
} from "@/components/pharmacy/pharmacy-badges";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils/cn";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { type MedicationWarning } from "@/types/pharmacy";

interface MedicationWarningPanelProps {
  warnings: MedicationWarning[];
  canManage?: boolean;
  loadingId?: string;
  onAcknowledge?: (warning: MedicationWarning) => void;
}

const SEVERITY_RANK: Record<MedicationWarning["severity"], number> = {
  critical: 0,
  warning: 1,
  info: 2,
};

/**
 * Medication warning panel. Sorts open warnings by severity so critical issues
 * sit at the top of the card. Critical rows take a destructive border, ring,
 * and bold treatment so they break the visual scan — same color-safe contract
 * as the laboratory critical-value chip.
 *
 * Acknowledged warnings collapse to a single-line summary so the panel stays
 * dense even on long-running orders.
 */
export function MedicationWarningPanel({
  warnings,
  canManage,
  loadingId,
  onAcknowledge,
}: MedicationWarningPanelProps) {
  const openWarnings = warnings
    .filter((warning) => !warning.acknowledgedAt)
    .sort((a, b) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity]);
  const acknowledged = warnings
    .filter((warning) => Boolean(warning.acknowledgedAt))
    .sort((a, b) => (b.acknowledgedAt ?? "").localeCompare(a.acknowledgedAt ?? ""));

  const criticalCount = openWarnings.filter((w) => w.severity === "critical").length;

  return (
    <Card
      className={cn(
        criticalCount > 0 && "border-2 border-destructive/50 bg-destructive/5",
      )}
    >
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2">
              {criticalCount > 0 ? (
                <AlertTriangle className="h-4 w-4 text-destructive" />
              ) : (
                <ShieldCheck className="h-4 w-4 text-muted-foreground" />
              )}
              Medication warnings
              {openWarnings.length > 0 ? (
                <span className="font-mono text-xs text-muted-foreground tabular-nums">
                  {openWarnings.length} open
                </span>
              ) : null}
            </CardTitle>
            <CardDescription>
              Allergy, interaction, and controlled-substance checks. Critical warnings block release until acknowledged.
            </CardDescription>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        {warnings.length === 0 ? (
          <p className="rounded-md border border-dashed border-border bg-surface/40 px-3 py-2 text-xs text-muted-foreground">
            No medication warnings on this order.
          </p>
        ) : (
          <>
            {openWarnings.map((warning) => {
              const critical = warning.severity === "critical";
              return (
                <div
                  key={warning.id}
                  className={cn(
                    "rounded-md border bg-surface-elevated p-3",
                    critical
                      ? "border-destructive/60 ring-1 ring-destructive/30"
                      : "border-border",
                  )}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <MedicationWarningBadge severity={warning.severity} type={warning.warningType} />
                        <span className="text-[11px] uppercase tracking-widest text-muted-foreground">
                          {WARNING_TYPE_LABELS[warning.warningType]} · {formatRelative(warning.createdAt)}
                        </span>
                      </div>
                      <p className={cn("text-sm", critical && "font-semibold text-destructive")}>
                        {warning.message}
                      </p>
                      {warning.notes ? (
                        <p className="text-xs text-muted-foreground">
                          Notes: {warning.notes}
                        </p>
                      ) : null}
                    </div>
                    {canManage && onAcknowledge ? (
                      <Button
                        size="sm"
                        variant={critical ? "outline" : "outline"}
                        className={critical ? "border-destructive/40 text-destructive hover:bg-destructive/10" : undefined}
                        loading={loadingId === warning.id}
                        onClick={() => onAcknowledge(warning)}
                      >
                        <CheckCircle2 className="h-4 w-4" />
                        Acknowledge
                      </Button>
                    ) : null}
                  </div>
                </div>
              );
            })}
            {acknowledged.length > 0 ? (
              <div className="space-y-1.5 border-t border-border/40 pt-3">
                <p className="text-[11px] uppercase tracking-widest text-muted-foreground">
                  Acknowledged ({acknowledged.length})
                </p>
                <ul className="space-y-1">
                  {acknowledged.map((warning) => (
                    <li
                      key={warning.id}
                      className="flex flex-wrap items-center gap-2 rounded-md border border-border/60 bg-surface px-2 py-1.5 text-xs"
                    >
                      <MedicationWarningBadge severity={warning.severity} type={warning.warningType} />
                      <span className="min-w-0 flex-1 truncate text-muted-foreground">
                        {warning.message}
                      </span>
                      <span
                        className="text-[11px] text-muted-foreground"
                        title={warning.acknowledgedAt ? formatDateTime(warning.acknowledgedAt) : undefined}
                      >
                        {warning.acknowledgedByName ?? "—"}
                        {warning.acknowledgedAt ? ` · ${formatRelative(warning.acknowledgedAt)}` : ""}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </>
        )}
      </CardContent>
    </Card>
  );
}
