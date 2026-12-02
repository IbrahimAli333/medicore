"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useMemo, useRef } from "react";

/**
 * URL-synchronized state for filters. Keys whose values equal the supplied
 * default are removed from the URL so the address bar stays clean.
 *
 * Usage:
 *   const [filters, setFilters, reset] = useUrlState({
 *     search: "",
 *     status: "all",
 *     departmentId: "all",
 *   });
 *   <Input value={filters.search}
 *          onChange={(e) => setFilters({ search: e.target.value })} />
 */
export function useUrlState<T extends Record<string, string>>(
  defaults: T,
): [T, (patch: Partial<T>) => void, () => void] {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();

  // Freeze defaults across renders so the memo key stays stable.
  const defaultsRef = useRef(defaults);

  const state = useMemo(() => {
    const out = { ...defaultsRef.current } as T;
    for (const key of Object.keys(defaultsRef.current) as (keyof T)[]) {
      const val = params.get(key as string);
      if (val != null) {
        (out as Record<string, string>)[key as string] = val;
      }
    }
    return out;
  }, [params]);

  const setState = useCallback(
    (patch: Partial<T>) => {
      const next = new URLSearchParams(params.toString());
      for (const [k, v] of Object.entries(patch)) {
        if (
          v == null ||
          v === "" ||
          v === defaultsRef.current[k as keyof T]
        ) {
          next.delete(k);
        } else {
          next.set(k, v as string);
        }
      }
      const qs = next.toString();
      router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
    },
    [router, pathname, params],
  );

  const reset = useCallback(() => {
    router.replace(pathname, { scroll: false });
  }, [router, pathname]);

  return [state, setState, reset];
}
