"use client";

import { useQuery } from "@tanstack/react-query";

import { analyticsApi } from "@/lib/api/analytics";
import { useHospitalStore } from "@/store/hospital-store";
import { type AnalyticsCommandCenterParams } from "@/types/analytics";

export const analyticsKeys = {
  all: (hospitalId?: string | null) => ["analytics", hospitalId ?? "global"] as const,
  departments: (hospitalId?: string | null) => [...analyticsKeys.all(hospitalId), "departments"] as const,
  commandCenter: (hospitalId: string | null | undefined, params?: AnalyticsCommandCenterParams) =>
    [...analyticsKeys.all(hospitalId), "command-center", params ?? {}] as const,
};

export function useAnalyticsDepartments() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: analyticsKeys.departments(hospitalId),
    queryFn: analyticsApi.departments,
  });
}

export function useAnalyticsCommandCenter(params?: AnalyticsCommandCenterParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: analyticsKeys.commandCenter(hospitalId, params),
    queryFn: () => analyticsApi.commandCenter(params),
    refetchInterval: 60_000,
  });
}

