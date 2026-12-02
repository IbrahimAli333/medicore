import { type ID, type ISODateString } from "./common";

export type AuditCategory = string;

export type AuditSeverity = "info" | "notice" | "warning" | "critical";

export interface AuditLog {
  id: ID;
  at: ISODateString;
  actor: string;
  actorRole: string;
  category: AuditCategory;
  action: string;
  resource: string;
  ip?: string;
  severity: AuditSeverity;
  context?: Record<string, unknown>;
}
