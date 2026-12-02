import { type ID, type ISODateString } from "./common";

export type NotificationPriority = "info" | "warning" | "critical";
export type NotificationChannel = "in_app" | "email" | "sms" | "push" | "pager";

export interface LocalizedText {
  en: string;
  az: string;
  ru: string;
}

export interface NotificationDelivery {
  id: ID;
  channel: NotificationChannel | string;
  status: "queued" | "delivered" | "failed" | "skipped" | string;
  destination?: string;
  providerMessageId?: string;
  error?: string;
  attemptedAt?: ISODateString;
  deliveredAt?: ISODateString;
  createdAt: ISODateString;
}

export interface NotificationItem {
  id: ID;
  eventType: string;
  priority: NotificationPriority;
  category: string;
  title: string;
  message: string;
  titleI18n?: LocalizedText;
  messageI18n?: LocalizedText;
  sourceModule?: string;
  sourceEntityType?: string;
  sourceEntityId?: string;
  patientId?: ID;
  departmentId?: ID;
  targetUserId?: ID;
  targetStaffProfileId?: ID;
  targetDepartmentId?: ID;
  targetRoles: string[];
  broadcast: boolean;
  deliveryChannels: string[];
  metadata?: Record<string, unknown>;
  expiresAt?: ISODateString;
  createdById?: ID;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  readAt?: ISODateString;
  dismissedAt?: ISODateString;
  archivedAt?: ISODateString;
  isRead: boolean;
  isDismissed: boolean;
  isArchived: boolean;
  deliveries: NotificationDelivery[];
}

export interface NotificationUnreadCount {
  unread: number;
  critical: number;
}

export interface ActivityEvent {
  id: ID;
  eventType: string;
  priority: NotificationPriority;
  category: string;
  sourceModule: string;
  sourceEntityType?: string;
  sourceEntityId?: string;
  title: string;
  description: string;
  titleI18n?: LocalizedText;
  descriptionI18n?: LocalizedText;
  actorId?: ID;
  patientId?: ID;
  departmentId?: ID;
  metadata?: Record<string, unknown>;
  createdAt: ISODateString;
}

export interface NotificationListParams {
  page?: number;
  pageSize?: number;
  read?: boolean;
  priority?: NotificationPriority;
  sourceModule?: string;
  patientId?: ID;
  includeDismissed?: boolean;
  includeArchived?: boolean;
}

export interface ActivityEventListParams {
  page?: number;
  pageSize?: number;
  q?: string;
  eventType?: string;
  priority?: NotificationPriority;
  sourceModule?: string;
  patientId?: ID;
  departmentId?: ID;
  createdFrom?: ISODateString;
  createdTo?: ISODateString;
}

