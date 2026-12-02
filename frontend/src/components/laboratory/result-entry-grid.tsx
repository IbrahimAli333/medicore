"use client";

import { Save, ShieldCheck } from "lucide-react";
import * as React from "react";

import { ResultFlagBadge } from "@/components/laboratory/lab-status-badge";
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
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils/cn";
import {
  type LabOrder,
  type LabTest,
  type ResultFlag,
} from "@/types/laboratory";

export interface ResultEntryRow {
  testCode: string;
  testName: string;
  value: string;
  unit?: string;
  flag: ResultFlag;
  referenceLow?: number;
  referenceHigh?: number;
  referenceText?: string;
}

interface ResultEntryGridProps {
  order: LabOrder;
  canVerify?: boolean;
  onSaveDraft?: (rows: ResultEntryRow[], notes: string) => void;
  onVerify?: (rows: ResultEntryRow[], notes: string) => void;
}

export function ResultEntryGrid({
  order,
  canVerify,
  onSaveDraft,
  onVerify,
}: ResultEntryGridProps) {
  const [values, setValues] = React.useState<Record<string, string>>(() =>
    Object.fromEntries(
      order.tests.map((test) => [
        test.code,
        order.results.find((result) => result.testCode === test.code)?.value ?? "",
      ]),
    ),
  );
  const [notes, setNotes] = React.useState("");
  const inputRefs = React.useRef<Record<string, HTMLInputElement | null>>({});

  React.useEffect(() => {
    setValues(
      Object.fromEntries(
        order.tests.map((test) => [
          test.code,
          order.results.find((result) => result.testCode === test.code)?.value ?? "",
        ]),
      ),
    );
    setNotes("");
  }, [order]);

  const rows = React.useMemo<ResultEntryRow[]>(
    () =>
      order.tests.map((test) => ({
        testCode: test.code,
        testName: test.name,
        value: values[test.code] ?? "",
        unit: test.unit,
        flag: flagFromValue(test, values[test.code] ?? ""),
        referenceLow: test.referenceLow,
        referenceHigh: test.referenceHigh,
        referenceText: test.referenceText,
      })),
    [order.tests, values],
  );

  const hasCritical = rows.some((row) => row.flag === "critical_low" || row.flag === "critical_high");
  const complete = rows.every((row) => row.value.trim().length > 0);

  function focusByOffset(currentIndex: number, offset: number) {
    const next = order.tests[currentIndex + offset];
    if (next) inputRefs.current[next.code]?.focus();
  }

  function onInputKeyDown(event: React.KeyboardEvent<HTMLInputElement>, index: number) {
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
      event.preventDefault();
      if (complete && canVerify) onVerify?.(rows, notes);
      return;
    }

    if (event.key === "Enter" || event.key === "ArrowDown") {
      event.preventDefault();
      focusByOffset(index, 1);
    }

    if (event.key === "ArrowUp") {
      event.preventDefault();
      focusByOffset(index, -1);
    }
  }

  return (
    <div className="overflow-hidden rounded-lg border border-border bg-surface">
      <div className="flex flex-col gap-3 border-b border-border bg-surface-elevated px-4 py-3 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-sm font-semibold">Result entry - {order.panelName}</p>
          <p className="text-xs text-muted-foreground">
            {order.orderNumber} - MRN {order.patientMrn} - {order.patientName}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <span className="rounded border border-border px-2 py-1 font-mono">Enter: next row</span>
          <span className="rounded border border-border px-2 py-1 font-mono">Ctrl/Cmd+Enter: verify</span>
        </div>
      </div>

      {hasCritical ? (
        <div className="border-b border-destructive/30 bg-destructive/5 px-4 py-2 text-xs font-medium text-destructive">
          Critical value present. Verify only after provider notification workflow is documented.
        </div>
      ) : null}

      <div className="max-h-[420px] overflow-auto">
        <Table>
          <TableHeader className="sticky top-0 z-10 bg-surface-elevated">
            <TableRow className="hover:bg-transparent">
              <TableHead className="h-8 px-3">Code</TableHead>
              <TableHead className="h-8 px-3">Test</TableHead>
              <TableHead className="h-8 px-3">Value</TableHead>
              <TableHead className="h-8 px-3">Unit</TableHead>
              <TableHead className="h-8 px-3">Reference</TableHead>
              <TableHead className="h-8 px-3">Flag</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row, index) => {
              const critical = row.flag === "critical_low" || row.flag === "critical_high";
              return (
                <TableRow
                  key={row.testCode}
                  className={cn(
                    critical && "bg-destructive/5 outline outline-1 outline-destructive/30",
                  )}
                >
                  <TableCell className="px-3 py-1.5 font-mono text-xs">{row.testCode}</TableCell>
                  <TableCell className="px-3 py-1.5 text-sm font-medium">{row.testName}</TableCell>
                  <TableCell className="px-3 py-1.5">
                    <Input
                      ref={(node) => {
                        inputRefs.current[row.testCode] = node;
                      }}
                      value={row.value}
                      onChange={(event) =>
                        setValues((current) => ({
                          ...current,
                          [row.testCode]: event.target.value,
                        }))
                      }
                      onKeyDown={(event) => onInputKeyDown(event, index)}
                      inputMode="decimal"
                      className="h-8 min-w-[110px] font-mono"
                      aria-label={`${row.testName} result value`}
                    />
                  </TableCell>
                  <TableCell className="px-3 py-1.5 text-xs text-muted-foreground">
                    {row.unit ?? "-"}
                  </TableCell>
                  <TableCell className="px-3 py-1.5 text-xs text-muted-foreground">
                    {formatReference(row)}
                  </TableCell>
                  <TableCell className="px-3 py-1.5">
                    <ResultFlagBadge flag={row.flag} />
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>

      <div className="grid gap-3 border-t border-border bg-surface-elevated p-4 lg:grid-cols-[1fr_auto] lg:items-end">
        <Textarea
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          placeholder="Analyzer notes, dilution, rerun details, or provider notification context..."
          className="min-h-[72px]"
          aria-label="Result notes"
        />
        <div className="flex flex-wrap justify-end gap-2">
          <Button
            variant="outline"
            onClick={() => onSaveDraft?.(rows, notes)}
            disabled={!canVerify}
          >
            <Save className="h-4 w-4" />
            Save draft
          </Button>
          <Button
            onClick={() => onVerify?.(rows, notes)}
            disabled={!canVerify || !complete}
          >
            <ShieldCheck className="h-4 w-4" />
            Verify results
          </Button>
        </div>
      </div>
    </div>
  );
}

function flagFromValue(test: LabTest, raw: string): ResultFlag {
  const trimmed = raw.trim();
  if (!trimmed) return "pending";

  const numeric = Number(trimmed);
  if (!Number.isNaN(numeric)) {
    if (test.criticalLow != null && numeric <= test.criticalLow) return "critical_low";
    if (test.criticalHigh != null && numeric >= test.criticalHigh) return "critical_high";
    if (test.referenceLow != null && numeric < test.referenceLow) return "low";
    if (test.referenceHigh != null && numeric > test.referenceHigh) return "high";
    return "normal";
  }

  if (test.referenceText) {
    return trimmed.toLowerCase() === test.referenceText.toLowerCase()
      ? "normal"
      : "abnormal";
  }

  return "abnormal";
}

function formatReference(row: ResultEntryRow): string {
  if (row.referenceText) return row.referenceText;
  if (row.referenceLow != null && row.referenceHigh != null) {
    return `${row.referenceLow}-${row.referenceHigh}`;
  }
  if (row.referenceLow != null) return `>${row.referenceLow}`;
  if (row.referenceHigh != null) return `<${row.referenceHigh}`;
  return "-";
}
