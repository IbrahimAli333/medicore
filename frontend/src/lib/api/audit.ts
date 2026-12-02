import { type AuditLog, type AuditCategory, type AuditSeverity } from "@/types/audit";
import { type ListParams, type Paginated } from "@/types/common";

import { apiGet } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

type AuditLogDto = components["schemas"]["AuditLogRead"];

export interface AuditListParams extends ListParams {
  category?: AuditCategory;
  severity?: AuditSeverity;
  from?: string;
  to?: string;
  actor?: string;
}

function pageToBackendParams(params?: ListParams) {
  const page = params?.page ?? 1;
  const pageSize = params?.pageSize ?? 100;
  return {
    skip: (page - 1) * pageSize,
    limit: pageSize,
  };
}

function toPaginated<T>(data: T[], params?: ListParams): Paginated<T> {
  const page = params?.page ?? 1;
  const pageSize = params?.pageSize ?? 100;
  const exactTotal = (page - 1) * pageSize + data.length;
  return {
    data,
    page,
    pageSize,
    total: data.length === pageSize ? exactTotal + 1 : exactTotal,
    hasNext: data.length === pageSize,
  };
}

function severityFor(dto: AuditLogDto): AuditSeverity {
  if (dto.action === "access_denied" || dto.action.endsWith("_failure")) {
    return "warning";
  }
  return "info";
}

function toAuditLog(dto: AuditLogDto): AuditLog {
  return {
    id: dto.id,
    at: dto.created_at,
    actor: dto.actor_id ?? "system",
    actorRole: "—",
    category: dto.entity_type,
    action: dto.action,
    resource: dto.entity_id ?? "—",
    ip: dto.ip_address ?? undefined,
    severity: severityFor(dto),
    context: {
      hospitalId: dto.hospital_id,
      userAgent: dto.user_agent,
      details: dto.details,
    },
  };
}

export const auditApi = {
  list: async (params?: AuditListParams) => {
    const data = await apiGet<AuditLogDto[]>(endpoints.audit.logs, {
      params: pageToBackendParams(params),
    });
    return toPaginated(data.map(toAuditLog), params);
  },
};
