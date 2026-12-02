import {
  type ActivityEvent,
  type ActivityEventListParams,
  type LocalizedText,
  type NotificationDelivery,
  type NotificationItem,
  type NotificationListParams,
  type NotificationUnreadCount,
} from "@/types/notifications";

import { apiBaseUrl, apiGet, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

type NotificationDeliveryDto = components["schemas"]["NotificationDeliveryRead"];
type NotificationDto = components["schemas"]["NotificationRead"];
type ActivityEventDto = components["schemas"]["ActivityEventRead"];

function compactParams(params: Record<string, unknown>) {
  return Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== ""),
  );
}

function paginationParams(params?: { page?: number; pageSize?: number }) {
  const page = params?.page ?? 1;
  const pageSize = params?.pageSize ?? 25;
  return {
    skip: (page - 1) * pageSize,
    limit: pageSize,
  };
}

function localizedText(value?: Record<string, string> | null): LocalizedText | undefined {
  if (!value?.en || !value.az || !value.ru) return undefined;
  return { en: value.en, az: value.az, ru: value.ru };
}

function mapDelivery(dto: NotificationDeliveryDto): NotificationDelivery {
  return {
    id: dto.id,
    channel: dto.channel,
    status: dto.status,
    destination: dto.destination ?? undefined,
    providerMessageId: dto.provider_message_id ?? undefined,
    error: dto.error ?? undefined,
    attemptedAt: dto.attempted_at ?? undefined,
    deliveredAt: dto.delivered_at ?? undefined,
    createdAt: dto.created_at,
  };
}

function mapNotification(dto: NotificationDto): NotificationItem {
  return {
    id: dto.id,
    eventType: dto.event_type,
    priority: dto.priority,
    category: dto.category,
    title: dto.title,
    message: dto.message,
    titleI18n: localizedText(dto.title_i18n),
    messageI18n: localizedText(dto.message_i18n),
    sourceModule: dto.source_module ?? undefined,
    sourceEntityType: dto.source_entity_type ?? undefined,
    sourceEntityId: dto.source_entity_id ?? undefined,
    patientId: dto.patient_id ?? undefined,
    departmentId: dto.department_id ?? undefined,
    targetUserId: dto.target_user_id ?? undefined,
    targetStaffProfileId: dto.target_staff_profile_id ?? undefined,
    targetDepartmentId: dto.target_department_id ?? undefined,
    targetRoles: dto.target_roles ?? [],
    broadcast: dto.broadcast,
    deliveryChannels: dto.delivery_channels ?? [],
    metadata: dto.metadata_json ?? undefined,
    expiresAt: dto.expires_at ?? undefined,
    createdById: dto.created_by_id ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    readAt: dto.read_at ?? undefined,
    dismissedAt: dto.dismissed_at ?? undefined,
    archivedAt: dto.archived_at ?? undefined,
    isRead: dto.is_read,
    isDismissed: dto.is_dismissed,
    isArchived: dto.is_archived,
    deliveries: (dto.deliveries ?? []).map(mapDelivery),
  };
}

function mapActivity(dto: ActivityEventDto): ActivityEvent {
  return {
    id: dto.id,
    eventType: dto.event_type,
    priority: dto.priority,
    category: dto.category,
    sourceModule: dto.source_module,
    sourceEntityType: dto.source_entity_type ?? undefined,
    sourceEntityId: dto.source_entity_id ?? undefined,
    title: dto.title,
    description: dto.description,
    titleI18n: localizedText(dto.title_i18n),
    descriptionI18n: localizedText(dto.description_i18n),
    actorId: dto.actor_id ?? undefined,
    patientId: dto.patient_id ?? undefined,
    departmentId: dto.department_id ?? undefined,
    metadata: dto.metadata_json ?? undefined,
    createdAt: dto.created_at,
  };
}

function notificationParams(params?: NotificationListParams) {
  return compactParams({
    ...paginationParams(params),
    read: params?.read,
    priority: params?.priority,
    source_module: params?.sourceModule,
    patient_id: params?.patientId,
    include_dismissed: params?.includeDismissed,
    include_archived: params?.includeArchived,
  });
}

function activityParams(params?: ActivityEventListParams) {
  return compactParams({
    ...paginationParams(params),
    q: params?.q,
    event_type: params?.eventType,
    priority: params?.priority,
    source_module: params?.sourceModule,
    patient_id: params?.patientId,
    department_id: params?.departmentId,
    created_from: params?.createdFrom,
    created_to: params?.createdTo,
  });
}

export const notificationsApi = {
  streamUrl: (hospitalId: string, since?: string) => {
    const params = new URLSearchParams({ hospital_id: hospitalId });
    if (since) params.set("since", since);
    return `${apiBaseUrl}${endpoints.notifications.stream}?${params.toString()}`;
  },
  list: async (params?: NotificationListParams) => {
    const data = await apiGet<NotificationDto[]>(endpoints.notifications.list, {
      params: notificationParams(params),
    });
    return data.map(mapNotification);
  },
  unreadCount: () => apiGet<NotificationUnreadCount>(endpoints.notifications.unreadCount),
  markRead: async (id: string) => mapNotification(await apiPost<NotificationDto>(endpoints.notifications.markRead(id))),
  markUnread: async (id: string) => mapNotification(await apiPost<NotificationDto>(endpoints.notifications.markUnread(id))),
  dismiss: async (id: string) => mapNotification(await apiPost<NotificationDto>(endpoints.notifications.dismiss(id))),
  archive: async (id: string) => mapNotification(await apiPost<NotificationDto>(endpoints.notifications.archive(id))),
  bulkRead: (payload: { notificationIds?: string[]; priority?: string; sourceModule?: string; patientId?: string }) =>
    apiPost<NotificationUnreadCount>(endpoints.notifications.bulkRead, {
      notification_ids: payload.notificationIds ?? [],
      priority: payload.priority,
      source_module: payload.sourceModule,
      patient_id: payload.patientId,
    }),
  activity: async (params?: ActivityEventListParams) => {
    const data = await apiGet<ActivityEventDto[]>(endpoints.notifications.activity, {
      params: activityParams(params),
    });
    return data.map(mapActivity);
  },
  patientActivity: async (patientId: string, params?: Omit<ActivityEventListParams, "patientId">) => {
    const data = await apiGet<ActivityEventDto[]>(endpoints.notifications.patientActivity(patientId), {
      params: activityParams(params),
    });
    return data.map(mapActivity);
  },
};
