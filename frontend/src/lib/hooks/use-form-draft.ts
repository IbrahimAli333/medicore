"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { type FieldValues, type UseFormReturn } from "react-hook-form";

import { useDebounce } from "./use-debounce";

type FormDraftStorage = "local" | "session" | "memory" | "none";

const memoryDrafts = new Map<string, string>();

interface UseFormDraftOptions<TValues extends FieldValues> {
  /** Stable storage key (e.g. `"draft:patient-registration"`). */
  key: string;
  /** RHF instance — we use `watch` + `reset`. */
  form: UseFormReturn<TValues>;
  /** Debounce in ms before persisting. Default 500. */
  debounceMs?: number;
  /** Set to `false` to disable persistence (e.g. after a successful submit). */
  enabled?: boolean;
  /** Storage backend. Use "memory" for PHI or other sensitive forms. */
  storage?: FormDraftStorage;
}

/**
 * Mirrors React Hook Form values into a selected draft store. Browser storage
 * is available for non-sensitive forms; PHI-heavy forms should use "memory".
 *
 * Usage:
 *   const draft = useFormDraft({ key: "draft:patient", form, storage: "memory" });
 *   <Button onClick={draft.clear}>Discard draft</Button>
 */
export function useFormDraft<TValues extends FieldValues>({
  key,
  form,
  debounceMs = 500,
  enabled = true,
  storage = "local",
}: UseFormDraftOptions<TValues>) {
  const restoredRef = useRef(false);
  const lastPersistedRef = useRef<string | null>(null);
  const [readyToPersist, setReadyToPersist] = useState(false);
  const [restored, setRestored] = useState(false);
  const [values, setValues] = useState<TValues>(() => form.getValues());
  const debouncedValues = useDebounce(values, debounceMs);

  const readDraft = useCallback(() => {
    try {
      if (storage === "memory") return memoryDrafts.get(key) ?? null;
      if (storage === "none" || typeof window === "undefined") return null;
      const area = storage === "session" ? window.sessionStorage : window.localStorage;
      return area.getItem(key);
    } catch {
      return null;
    }
  }, [key, storage]);

  const writeDraft = useCallback((serialized: string) => {
    try {
      if (storage === "memory") {
        memoryDrafts.set(key, serialized);
        return;
      }
      if (storage === "none" || typeof window === "undefined") return;
      const area = storage === "session" ? window.sessionStorage : window.localStorage;
      area.setItem(key, serialized);
    } catch {
      // ignore
    }
  }, [key, storage]);

  const removeDraft = useCallback(() => {
    try {
      if (storage === "memory") {
        memoryDrafts.delete(key);
        return;
      }
      if (storage === "none" || typeof window === "undefined") return;
      const area = storage === "session" ? window.sessionStorage : window.localStorage;
      area.removeItem(key);
    } catch {
      // ignore
    }
  }, [key, storage]);

  useEffect(() => {
    const subscription = form.watch((nextValues) => {
      setValues(nextValues as TValues);
    });

    return () => subscription.unsubscribe();
  }, [form]);

  // Rehydrate once.
  useEffect(() => {
    if (restoredRef.current) return;
    restoredRef.current = true;

    try {
      const raw = readDraft();
      if (raw) {
        const parsed = JSON.parse(raw) as TValues;
        const restoredValues = { ...form.getValues(), ...parsed } as TValues;
        form.reset(restoredValues);
        setValues(restoredValues);
        lastPersistedRef.current = JSON.stringify(restoredValues);
        setRestored(true);
      } else {
        const currentValues = form.getValues();
        setValues(currentValues);
        lastPersistedRef.current = JSON.stringify(currentValues);
      }
    } catch {
      // ignore
    }

    setReadyToPersist(true);
  }, [form, readDraft]);

  // Persist on (debounced) change.
  useEffect(() => {
    if (!enabled || !readyToPersist) return;
    try {
      const serialized = JSON.stringify(debouncedValues);
      if (serialized === lastPersistedRef.current) return;
      writeDraft(serialized);
      lastPersistedRef.current = serialized;
    } catch {
      // ignore
    }
  }, [debouncedValues, enabled, readyToPersist, writeDraft]);

  const clear = useCallback(() => {
    removeDraft();
    lastPersistedRef.current = null;
    setRestored(false);
  }, [removeDraft]);

  const hasDraft = useCallback(() => {
    return Boolean(readDraft());
  }, [readDraft]);

  return useMemo(
    () => ({ clear, hasDraft, restored }),
    [clear, hasDraft, restored],
  );
}
