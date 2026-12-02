"use client";

import { useQuery } from "@tanstack/react-query";

import { receptionSearchApi, type ReceptionSearchParams } from "@/lib/api/reception-search";
import { useHospitalStore } from "@/store/hospital-store";

export const receptionSearchKeys = {
  all: (hospitalId?: string | null) => ["reception-search", hospitalId ?? "global"] as const,
  list: (hospitalId: string | null | undefined, params?: ReceptionSearchParams) =>
    [...receptionSearchKeys.all(hospitalId), params ?? {}] as const,
};

export function useReceptionSearch(params?: ReceptionSearchParams) {
  const hospitalId = useHospitalStore((state) => state.current?.id);
  return useQuery({
    queryKey: receptionSearchKeys.list(hospitalId, params),
    queryFn: () => receptionSearchApi.search(params),
  });
}
