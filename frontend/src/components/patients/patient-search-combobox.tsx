"use client";

import { History, Search, UserPlus, X } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Input } from "@/components/ui/input";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { useDebounce } from "@/lib/hooks/use-debounce";
import { useLocalStorage } from "@/lib/hooks/use-local-storage";
import { cn } from "@/lib/utils/cn";
import { formatDate, initials } from "@/lib/utils/format";
import { deriveAge, sexAbbrevKey } from "@/lib/utils/patient";
import { type Patient } from "@/types/patient";

const RECENT_KEY = "patients:recent";
const RECENT_LIMIT = 5;

interface PatientSearchComboboxProps {
  /** Pool to search over. Replace with a query-backed source once available. */
  patients: Patient[];
  /** Currently selected patient id, if any. */
  value?: string;
  onSelect: (patient: Patient) => void;
  onClear?: () => void;
  placeholder?: string;
  /** Auto-focus the input on mount. */
  autoFocus?: boolean;
  id?: string;
  inputClassName?: string;
}

interface RecentEntry {
  id: string;
  label: string;
}

/**
 * Type-ahead patient picker for booking & check-in flows. Surfaces last-viewed
 * patients when the input is empty so receptionists can re-pick a patient they
 * just touched without retyping. Fully keyboard-navigable.
 */
export function PatientSearchCombobox({
  patients,
  value,
  onSelect,
  onClear,
  placeholder,
  autoFocus,
  id,
  inputClassName,
}: PatientSearchComboboxProps) {
  const { t } = useI18n();
  const [query, setQuery] = React.useState("");
  const [open, setOpen] = React.useState(false);
  const [highlight, setHighlight] = React.useState(0);
  const wrapperRef = React.useRef<HTMLDivElement | null>(null);
  const inputRef = React.useRef<HTMLInputElement | null>(null);
  const debounced = useDebounce(query, 120);

  const [recent, setRecent] = useLocalStorage<RecentEntry[]>(RECENT_KEY, []);

  // Resolve selected label so the input reflects the picked patient when
  // controlled.
  const selected = React.useMemo(
    () => patients.find((p) => p.id === value),
    [patients, value],
  );

  // Keep input text in sync with selection when not actively searching.
  React.useEffect(() => {
    if (!open && selected) {
      setQuery(`${selected.firstName} ${selected.lastName} · ${selected.mrn}`);
    }
    if (!selected && !open) {
      // allow caller to clear externally
      setQuery("");
    }
  }, [open, selected]);

  // Close when clicking outside.
  React.useEffect(() => {
    if (!open) return;
    function onMouseDown(e: MouseEvent) {
      if (!wrapperRef.current?.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    window.addEventListener("mousedown", onMouseDown);
    return () => window.removeEventListener("mousedown", onMouseDown);
  }, [open]);

  /* ── derived view ────────────────────────────────────────────────── */
  const results = React.useMemo(() => {
    const q = debounced.trim().toLowerCase();
    if (!q) return [];
    return patients
      .filter((p) => {
        const haystack = `${p.firstName} ${p.lastName} ${p.mrn} ${p.phone ?? ""}`.toLowerCase();
        return haystack.includes(q);
      })
      .slice(0, 8);
  }, [debounced, patients]);

  const recentList = React.useMemo(() => {
    if (results.length > 0 || query.trim().length > 0) return [];
    return recent
      .map((r) => patients.find((p) => p.id === r.id))
      .filter((p): p is Patient => Boolean(p))
      .slice(0, RECENT_LIMIT);
  }, [recent, patients, query, results.length]);

  const visible = results.length > 0 ? results : recentList;
  const showEmpty = query.trim().length > 0 && results.length === 0;

  // Keep highlight in range as results change.
  React.useEffect(() => {
    setHighlight(0);
  }, [debounced, recentList.length, results.length]);

  function commit(p: Patient) {
    onSelect(p);
    setRecent((prev) => {
      const next = [
        { id: String(p.id), label: `${p.firstName} ${p.lastName}` },
        ...prev.filter((r) => r.id !== String(p.id)),
      ];
      return next.slice(0, RECENT_LIMIT);
    });
    setQuery(`${p.firstName} ${p.lastName} · ${p.mrn}`);
    setOpen(false);
  }

  function clear() {
    setQuery("");
    onClear?.();
    setOpen(true);
    inputRef.current?.focus();
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      setHighlight((h) => Math.min(visible.length - 1, h + 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlight((h) => Math.max(0, h - 1));
    } else if (e.key === "Enter") {
      const p = visible[highlight];
      if (p) {
        e.preventDefault();
        commit(p);
      }
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div ref={wrapperRef} className="relative">
      <div className="relative">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          ref={inputRef}
          id={id}
          role="combobox"
          aria-expanded={open}
          aria-autocomplete="list"
          aria-controls={id ? `${id}-listbox` : undefined}
          autoFocus={autoFocus}
          spellCheck={false}
          autoComplete="off"
          className={cn("pl-9 pr-9", inputClassName)}
          placeholder={placeholder ?? t("patientSearch.placeholder")}
          value={query}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
            if (selected && e.target.value === "") onClear?.();
          }}
          onKeyDown={onKeyDown}
        />
        {query ? (
          <button
            type="button"
            onClick={clear}
            aria-label={t("common.clear")}
            className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-muted-foreground hover:text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        ) : null}
      </div>

      {open ? (
        <div
          id={id ? `${id}-listbox` : undefined}
          role="listbox"
          className="absolute left-0 right-0 top-full z-30 mt-1 max-h-[28rem] overflow-y-auto rounded-md border border-border bg-popover p-1 shadow-lg"
        >
          {recentList.length > 0 ? (
            <p className="px-2 pb-1 pt-1 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
              <History className="mr-1 inline-block h-3 w-3" />
              {t("patientSearch.recent")}
            </p>
          ) : null}
          {visible.map((p, i) => (
            <PatientRow
              key={p.id}
              patient={p}
              active={i === highlight}
              onMouseEnter={() => setHighlight(i)}
              onMouseDown={(e) => {
                // mousedown to fire before onBlur
                e.preventDefault();
                commit(p);
              }}
            />
          ))}
          {showEmpty ? (
            <div className="px-2 py-6 text-center">
              <p className="text-sm font-medium">{t("patientSearch.noMatches")}</p>
              <p className="mt-1 text-xs text-muted-foreground">
                {t("patientSearch.noMatchesDesc")}
              </p>
              <Link
                href={routes.patients.new}
                className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
              >
                <UserPlus className="h-3 w-3" /> {t("patientSearch.registerNew")}
              </Link>
            </div>
          ) : null}
          {!showEmpty && visible.length === 0 ? (
            <p className="px-2 py-6 text-center text-xs text-muted-foreground">
              {t("patientSearch.startTyping")}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function PatientRow({
  patient,
  active,
  onMouseEnter,
  onMouseDown,
}: {
  patient: Patient;
  active: boolean;
  onMouseEnter: () => void;
  onMouseDown: (e: React.MouseEvent) => void;
}) {
  const { t } = useI18n();
  const age = deriveAge(patient.dateOfBirth);
  return (
    <div
      role="option"
      aria-selected={active}
      onMouseEnter={onMouseEnter}
      onMouseDown={onMouseDown}
      className={cn(
        "flex cursor-pointer items-center gap-3 rounded-sm px-2 py-1.5",
        active ? "bg-accent text-accent-foreground" : "hover:bg-accent/60",
      )}
    >
      <Avatar className="h-7 w-7">
        <AvatarFallback className="bg-primary/15 text-primary text-[10px]">
          {initials(`${patient.firstName} ${patient.lastName}`)}
        </AvatarFallback>
      </Avatar>
      <div className="flex min-w-0 flex-1 flex-col leading-tight">
        <p className="truncate text-sm">
          <span className="font-medium">
            {patient.firstName} {patient.lastName}
          </span>
          <span className="ml-1.5 text-muted-foreground">
            {age != null ? `${age} ${t("common.yearsShort")}` : "—"} {t(sexAbbrevKey(patient.sex))}
          </span>
        </p>
        <p className="truncate text-[11px] text-muted-foreground">
          <span className="font-mono">{t("common.mrn")} {patient.mrn}</span>
          <span className="mx-1 text-border">·</span>
          {t("common.dob")} {formatDate(patient.dateOfBirth, "d MMM yyyy")}
          {patient.primaryInsurance ? (
            <>
              <span className="mx-1 text-border">·</span>
              {patient.primaryInsurance}
            </>
          ) : null}
        </p>
      </div>
    </div>
  );
}
