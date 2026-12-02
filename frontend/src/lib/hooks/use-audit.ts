"use client";

import { useQuery } from "@tanstack/react-query";

import { auditApi, type AuditListParams } from "@/lib/api/audit";
import { useHospitalStore } from "@/store/hospital-store";

export const auditKeys = {
  all: (hospitalId?: string | null) => ["audit-logs", hospitalId ?? "global"] as const,
  list: (hospitalId: string | null | undefined, params?: AuditListParams) =>
    [...auditKeys.all(hospitalId), "list", params ?? {}] as const,
};

export function useAuditLogs(params?: AuditListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: auditKeys.list(hospitalId, params),
    queryFn: () => auditApi.list(params),
  });
}
