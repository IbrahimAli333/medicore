"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { notificationsApi } from "@/lib/api/notifications";
import { useHospitalStore } from "@/store/hospital-store";
import {
  type ActivityEventListParams,
  type NotificationListParams,
} from "@/types/notifications";

export const notificationKeys = {
  all: (hospitalId?: string | null) => ["notifications", hospitalId ?? "global"] as const,
  list: (hospitalId: string | null | undefined, params?: NotificationListParams) =>
    [...notificationKeys.all(hospitalId), "list", params ?? {}] as const,
  unreadCount: (hospitalId?: string | null) => [...notificationKeys.all(hospitalId), "unread-count"] as const,
  activity: (hospitalId?: string | null) => [...notificationKeys.all(hospitalId), "activity"] as const,
  activityList: (hospitalId: string | null | undefined, params?: ActivityEventListParams) =>
    [...notificationKeys.activity(hospitalId), params ?? {}] as const,
  patientActivity: (hospitalId: string | null | undefined, patientId?: string, params?: Omit<ActivityEventListParams, "patientId">) =>
    [...notificationKeys.activity(hospitalId), "patient", patientId ?? "", params ?? {}] as const,
};

function useNotificationInvalidation() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return {
    hospitalId,
    invalidateNotifications: () => {
      queryClient.invalidateQueries({ queryKey: notificationKeys.all(hospitalId) });
    },
  };
}

export function useNotifications(params?: NotificationListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: notificationKeys.list(hospitalId, params),
    queryFn: () => notificationsApi.list(params),
    refetchInterval: 30_000,
  });
}

export function useNotificationEventStream() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);

  useEffect(() => {
    if (!hospitalId || typeof EventSource === "undefined") return;
    const source = new EventSource(notificationsApi.streamUrl(hospitalId), {
      withCredentials: true,
    });
    const invalidate = () => {
      queryClient.invalidateQueries({ queryKey: notificationKeys.all(hospitalId) });
    };
    source.addEventListener("notification.created", invalidate);
    source.addEventListener("activity.created", invalidate);
    return () => source.close();
  }, [hospitalId, queryClient]);
}

export function useUnreadNotificationCount() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: notificationKeys.unreadCount(hospitalId),
    queryFn: notificationsApi.unreadCount,
    refetchInterval: 30_000,
  });
}

export function useCriticalNotifications(limit = 5) {
  return useNotifications({
    pageSize: limit,
    priority: "critical",
    read: false,
  });
}

export function useMarkNotificationRead() {
  const { invalidateNotifications } = useNotificationInvalidation();
  return useMutation({
    mutationFn: notificationsApi.markRead,
    onSuccess: invalidateNotifications,
  });
}

export function useMarkNotificationUnread() {
  const { invalidateNotifications } = useNotificationInvalidation();
  return useMutation({
    mutationFn: notificationsApi.markUnread,
    onSuccess: invalidateNotifications,
  });
}

export function useDismissNotification() {
  const { invalidateNotifications } = useNotificationInvalidation();
  return useMutation({
    mutationFn: notificationsApi.dismiss,
    onSuccess: invalidateNotifications,
  });
}

export function useArchiveNotification() {
  const { invalidateNotifications } = useNotificationInvalidation();
  return useMutation({
    mutationFn: notificationsApi.archive,
    onSuccess: invalidateNotifications,
  });
}

export function useBulkMarkNotificationsRead() {
  const { invalidateNotifications } = useNotificationInvalidation();
  return useMutation({
    mutationFn: notificationsApi.bulkRead,
    onSuccess: invalidateNotifications,
  });
}

export function useActivityEvents(params?: ActivityEventListParams, options?: { enabled?: boolean }) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: notificationKeys.activityList(hospitalId, params),
    queryFn: () => notificationsApi.activity(params),
    refetchInterval: 60_000,
    enabled: options?.enabled ?? true,
  });
}

export function usePatientActivityEvents(
  patientId?: string,
  params?: Omit<ActivityEventListParams, "patientId">,
  options?: { enabled?: boolean },
) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: notificationKeys.patientActivity(hospitalId, patientId, params),
    queryFn: () => notificationsApi.patientActivity(patientId!, params),
    enabled: Boolean(patientId) && (options?.enabled ?? true),
  });
}
