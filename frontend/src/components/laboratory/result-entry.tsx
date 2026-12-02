"use client";

import { CheckCircle2, ChevronRight, Save } from "lucide-react";
import * as React from "react";

import {
  ResultFlagChip,
  VerificationDot,
} from "@/components/laboratory/lab-badges";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { cn } from "@/lib/utils/cn";
import {
  type LabResult,
  type LabTest,
  type ResultFlag,
} from "@/types/laboratory";

interface EntryRow {
  testCode: string;
  test: LabTest;
  value: string;
  flag: ResultFlag;
  existing?: LabResult;
  dirty: boolean;
}

interface ResultEntryProps {
  tests: LabTest[];
  initialResults?: LabResult[];
  /** Disable inputs entirely (e.g. order is resulted or cancelled). */
  readOnly?: boolean;
  /** Save as draft / result_pending. */
  onSave?: (rows: EntryRow[]) => Promise<void> | void;
  /** Verify and release results to chart. */
  onVerify?: (rows: EntryRow[]) => Promise<void> | void;
  /** Per-critical acknowledgement (called recipient + notes). */
  onAcknowledgeCritical?: (row: EntryRow) => void;
  saving?: boolean;
  verifying?: boolean;
}

/**
 * Keyboard-heavy result entry. Each row carries a single analyte; the form
 * auto-flags values as the tech types so out-of-range and critical numbers
 * surface immediately.
 *
 * Shortcuts:
 *   Enter          advance to next input
 *   Shift+Enter    move to previous input
 *   ⌘+S / Ctrl+S   save draft
 *   ⌘+Enter        verify & release (or save if no verify handler)
 *   Esc            clear current input
 */
export function ResultEntry({
  tests,
  initialResults = [],
  readOnly,
  onSave,
  onVerify,
  onAcknowledgeCritical,
  saving,
  verifying,
}: ResultEntryProps) {
  const initialRows: EntryRow[] = React.useMemo(
    () =>
      tests.map((test) => {
        const existing = initialResults.find((r) => r.testCode === test.code);
        return {
          testCode: test.code,
          test,
          value: existing?.value ?? "",
          flag: existing?.flag ?? "pending",
          existing,
          dirty: false,
        };
      }),
    [tests, initialResults],
  );

  const [rows, setRows] = React.useState<EntryRow[]>(initialRows);
  const inputRefs = React.useRef<Array<HTMLInputElement | null>>([]);
  const [announce, setAnnounce] = React.useState("");

  // Re-seed when the upstream props change (e.g. data refetches).
  React.useEffect(() => setRows(initialRows), [initialRows]);

  function updateRow(idx: number, value: string) {
    setRows((prev) => {
      const next = [...prev];
      const cur = next[idx];
      if (!cur) return prev;
      const flag = flagFromValue(cur.test, value);
      next[idx] = { ...cur, value, flag, dirty: true };
      // Announce out-of-range to screen readers without spamming.
      if (
        value &&
        (flag === "high" ||
          flag === "low" ||
          flag === "critical_high" ||
          flag === "critical_low")
      ) {
        setAnnounce(
          `${cur.test.name} ${value}${cur.test.unit ? ` ${cur.test.unit}` : ""} flagged ${flag.replace("_", " ")}`,
        );
      }
      return next;
    });
  }

  function focusInput(idx: number) {
    const target = inputRefs.current[idx];
    if (target) {
      target.focus();
      target.select();
    }
  }

  function onRowKeyDown(idx: number, e: React.KeyboardEvent<HTMLInputElement>) {
    const mod = e.metaKey || e.ctrlKey;

    if (mod && e.key === "Enter") {
      e.preventDefault();
      void (onVerify ?? onSave)?.(rows);
      return;
    }
    if (mod && e.key.toLowerCase() === "s") {
      e.preventDefault();
      void onSave?.(rows);
      return;
    }
    if (e.key === "Enter") {
      e.preventDefault();
      const next = e.shiftKey ? idx - 1 : idx + 1;
      if (next >= 0 && next < rows.length) {
        focusInput(next);
      } else if (!e.shiftKey) {
        // Last row → trigger save.
        void onSave?.(rows);
      }
    } else if (e.key === "Escape") {
      e.preventDefault();
      updateRow(idx, "");
    }
  }

  const hasCritical = rows.some(
    (r) =>
      r.flag === "critical_low" || r.flag === "critical_high",
  );
  const dirtyCount = rows.filter((r) => r.dirty).length;
  const completeCount = rows.filter((r) => r.value.trim() !== "").length;
  const unacknowledgedCritical = rows.filter(
    (r) =>
      (r.flag === "critical_low" || r.flag === "critical_high") &&
      !r.existing?.criticalAck,
  );

  return (
    <div className="space-y-3">
      <div className="overflow-hidden rounded-lg border border-border bg-surface">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="w-[40%]">Test</TableHead>
              <TableHead className="w-[120px]">Reference</TableHead>
              <TableHead className="w-[180px]">Value</TableHead>
              <TableHead className="w-[60px]">Unit</TableHead>
              <TableHead>Flag</TableHead>
              <TableHead className="w-[40px] text-right" aria-label="Verification" />
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row, idx) => {
              const isCritical =
                row.flag === "critical_low" || row.flag === "critical_high";
              const refRange =
                row.test.referenceLow != null && row.test.referenceHigh != null
                  ? `${row.test.referenceLow}–${row.test.referenceHigh}`
                  : row.test.referenceText ?? "—";
              return (
                <TableRow
                  key={row.testCode}
                  className={cn(
                    "hover:bg-transparent",
                    isCritical && "bg-destructive/5",
                  )}
                >
                  <TableCell className="px-3 py-1.5 align-middle">
                    <div className="flex min-w-0 flex-col">
                      <span className="truncate text-sm font-medium">
                        {row.test.name}
                      </span>
                      <span className="font-mono text-[10px] text-muted-foreground">
                        {row.test.code}
                      </span>
                    </div>
                  </TableCell>
                  <TableCell className="px-3 py-1.5 align-middle">
                    <span className="font-mono text-xs text-muted-foreground tabular-nums">
                      {refRange}
                    </span>
                  </TableCell>
                  <TableCell className="px-3 py-1.5 align-middle">
                    <Input
                      ref={(el) => {
                        inputRefs.current[idx] = el;
                      }}
                      value={row.value}
                      onChange={(e) => updateRow(idx, e.target.value)}
                      onKeyDown={(e) => onRowKeyDown(idx, e)}
                      readOnly={readOnly}
                      placeholder={row.test.unit ? `e.g. ${row.test.referenceLow ?? 0}` : "—"}
                      inputMode={row.test.referenceText ? "text" : "decimal"}
                      aria-label={`${row.test.name} value`}
                      className={cn(
                        "h-8 font-mono tabular-nums",
                        isCritical &&
                          "border-destructive/60 ring-1 ring-destructive/40",
                        row.flag === "high" || row.flag === "low"
                          ? "border-warning/60"
                          : null,
                      )}
                    />
                  </TableCell>
                  <TableCell className="px-3 py-1.5 align-middle">
                    <span className="text-xs text-muted-foreground">
                      {row.test.unit ?? "—"}
                    </span>
                  </TableCell>
                  <TableCell className="px-3 py-1.5 align-middle">
                    <ResultFlagChip flag={row.flag} compact />
                  </TableCell>
                  <TableCell className="px-3 py-1.5 align-middle text-right">
                    <VerificationDot verifiedAt={row.existing?.verifiedAt} />
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>

      {/* SR-only live region for value changes that trip a flag. */}
      <p className="sr-only" aria-live="polite">
        {announce}
      </p>

      {hasCritical && unacknowledgedCritical.length > 0 ? (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-lg border-2 border-destructive/40 bg-destructive/5 p-3 text-sm"
        >
          <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-destructive/15 text-destructive">
            <ChevronRight className="h-4 w-4" />
          </span>
          <div className="flex-1 space-y-2">
            <p className="font-semibold text-destructive">
              {unacknowledgedCritical.length} critical{" "}
              {unacknowledgedCritical.length === 1 ? "value" : "values"} require
              provider notification before verify.
            </p>
            <ul className="space-y-1 text-xs text-muted-foreground">
              {unacknowledgedCritical.map((r) => (
                <li
                  key={r.testCode}
                  className="flex items-center justify-between gap-3 rounded border border-destructive/30 bg-surface px-2 py-1"
                >
                  <span>
                    <span className="font-medium text-foreground">
                      {r.test.name}
                    </span>
                    <span className="ml-2 font-mono tabular-nums">
                      {r.value} {r.test.unit}
                    </span>
                  </span>
                  {onAcknowledgeCritical ? (
                    <Button
                      size="sm"
                      variant="outline"
                      className="border-destructive/40 text-destructive hover:bg-destructive/10"
                      onClick={() => onAcknowledgeCritical(r)}
                    >
                      Acknowledge…
                    </Button>
                  ) : null}
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
        <div className="text-[11px] text-muted-foreground">
          <span className="tabular-nums">
            {completeCount}/{rows.length}
          </span>{" "}
          tests entered
          {dirtyCount > 0 ? (
            <>
              <span className="mx-1">·</span>
              <span className="text-warning">{dirtyCount} unsaved</span>
            </>
          ) : null}
          <span className="mx-1">·</span>
          <kbd className="rounded border border-border bg-muted px-1 font-mono">⏎</kbd>{" "}
          next ·{" "}
          <kbd className="rounded border border-border bg-muted px-1 font-mono">⌘S</kbd>{" "}
          save ·{" "}
          <kbd className="rounded border border-border bg-muted px-1 font-mono">⌘⏎</kbd>{" "}
          verify
        </div>
        <div className="flex items-center gap-2">
          {onSave ? (
            <Button
              variant="outline"
              size="sm"
              onClick={() => onSave(rows)}
              disabled={readOnly || saving || dirtyCount === 0}
              loading={saving}
            >
              <Save className="h-3.5 w-3.5" /> Save draft
            </Button>
          ) : null}
          {onVerify ? (
            <Button
              size="sm"
              onClick={() => onVerify(rows)}
              disabled={
                readOnly ||
                verifying ||
                completeCount === 0 ||
                unacknowledgedCritical.length > 0
              }
              loading={verifying}
              title={
                unacknowledgedCritical.length > 0
                  ? "Acknowledge all critical results before verifying"
                  : undefined
              }
            >
              <CheckCircle2 className="h-3.5 w-3.5" /> Verify &amp; release
            </Button>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export type { EntryRow as ResultEntryRow };

function flagFromValue(test: LabTest, raw: string): ResultFlag {
  const value = raw.trim();
  if (!value) return "pending";
  const numeric = Number(value);
  if (!Number.isNaN(numeric)) {
    if (test.criticalLow != null && numeric <= test.criticalLow) return "critical_low";
    if (test.criticalHigh != null && numeric >= test.criticalHigh) return "critical_high";
    if (test.referenceLow != null && numeric < test.referenceLow) return "low";
    if (test.referenceHigh != null && numeric > test.referenceHigh) return "high";
    return "normal";
  }
  if (test.referenceText) {
    return value.toLowerCase() === test.referenceText.toLowerCase() ? "normal" : "abnormal";
  }
  return "abnormal";
}
