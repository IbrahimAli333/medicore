"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  imagingApi,
  type ImagingAuditEventListParams,
  type ImagingModalityListParams,
  type ImagingOrderListParams,
} from "@/lib/api/imaging";
import { useHospitalStore } from "@/store/hospital-store";
import { type Paginated } from "@/types/common";
import {
  type CriticalFindingAckPayload,
  type CriticalFindingFlagPayload,
  type ImagingOrder,
  type ImagingOrderCreatePayload,
  type ImagingOrderUpdatePayload,
  type ImagingReportPayload,
  type ImagingSchedulePayload,
} from "@/types/imaging";

export const imagingKeys = {
  all: (hospitalId?: string | null) => ["imaging", hospitalId ?? "global"] as const,
  dashboard: (hospitalId?: string | null) => [...imagingKeys.all(hospitalId), "dashboard"] as const,
  modalities: (hospitalId?: string | null) => [...imagingKeys.all(hospitalId), "modalities"] as const,
  modalityList: (hospitalId: string | null | undefined, params?: ImagingModalityListParams) =>
    [...imagingKeys.modalities(hospitalId), params ?? {}] as const,
  orders: (hospitalId?: string | null) => [...imagingKeys.all(hospitalId), "orders"] as const,
  orderList: (hospitalId: string | null | undefined, params?: ImagingOrderListParams) =>
    [...imagingKeys.orders(hospitalId), params ?? {}] as const,
  orderDetail: (hospitalId: string | null | undefined, id: string) =>
    [...imagingKeys.orders(hospitalId), "detail", id] as const,
  criticalFindings: (hospitalId?: string | null) =>
    [...imagingKeys.all(hospitalId), "critical-findings"] as const,
  patientHistory: (hospitalId: string | null | undefined, patientId: string) =>
    [...imagingKeys.all(hospitalId), "patients", patientId, "history"] as const,
  auditEvents: (hospitalId?: string | null) => [...imagingKeys.all(hospitalId), "audit-events"] as const,
  auditEventList: (hospitalId: string | null | undefined, params?: ImagingAuditEventListParams) =>
    [...imagingKeys.auditEvents(hospitalId), params ?? {}] as const,
};

function updateOrderInPage(page: Paginated<ImagingOrder> | undefined, order: ImagingOrder) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === order.id ? order : item)),
  };
}

function useImagingInvalidation() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return {
    hospitalId,
    queryClient,
    invalidateImaging: () => {
      queryClient.invalidateQueries({ queryKey: imagingKeys.all(hospitalId) });
    },
    storeOrder: (order: ImagingOrder) => {
      queryClient.setQueriesData<Paginated<ImagingOrder>>(
        { queryKey: imagingKeys.orders(hospitalId) },
        (page) => updateOrderInPage(page, order),
      );
      queryClient.setQueryData(imagingKeys.orderDetail(hospitalId, order.id), order);
      queryClient.invalidateQueries({ queryKey: imagingKeys.dashboard(hospitalId) });
      queryClient.invalidateQueries({ queryKey: imagingKeys.criticalFindings(hospitalId) });
      queryClient.invalidateQueries({
        queryKey: imagingKeys.patientHistory(hospitalId, order.patientId),
      });
    },
  };
}

export function useImagingDashboard() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: imagingKeys.dashboard(hospitalId),
    queryFn: imagingApi.dashboard,
  });
}

export function useImagingModalities(params?: ImagingModalityListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: imagingKeys.modalityList(hospitalId, params),
    queryFn: () => imagingApi.listModalities(params),
  });
}

export function useImagingOrders(params?: ImagingOrderListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: imagingKeys.orderList(hospitalId, params),
    queryFn: () => imagingApi.listOrders(params),
  });
}

export function useImagingOrder(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: imagingKeys.orderDetail(hospitalId, id),
    queryFn: () => imagingApi.getOrder(id),
    enabled: Boolean(id),
  });
}

export function useCreateImagingOrder() {
  const { hospitalId, queryClient } = useImagingInvalidation();
  return useMutation({
    mutationFn: (payload: ImagingOrderCreatePayload) => imagingApi.createOrder(payload),
    onSuccess: (order) => {
      queryClient.invalidateQueries({ queryKey: imagingKeys.orders(hospitalId) });
      queryClient.invalidateQueries({ queryKey: imagingKeys.dashboard(hospitalId) });
      queryClient.setQueryData(imagingKeys.orderDetail(hospitalId, order.id), order);
    },
  });
}

export function useUpdateImagingOrder() {
  const { storeOrder } = useImagingInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: ImagingOrderUpdatePayload }) =>
      imagingApi.updateOrder(id, payload),
    onSuccess: storeOrder,
  });
}

export function useScheduleImagingOrder() {
  const { storeOrder } = useImagingInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: ImagingSchedulePayload }) =>
      imagingApi.scheduleOrder(id, payload),
    onSuccess: storeOrder,
  });
}

export function useCheckInImagingOrder() {
  const { storeOrder } = useImagingInvalidation();
  return useMutation({
    mutationFn: (id: string) => imagingApi.checkIn(id),
    onSuccess: storeOrder,
  });
}

export function useStartImagingStudy() {
  const { storeOrder } = useImagingInvalidation();
  return useMutation({
    mutationFn: (id: string) => imagingApi.startStudy(id),
    onSuccess: storeOrder,
  });
}

export function useCompleteImagingStudy() {
  const { storeOrder } = useImagingInvalidation();
  return useMutation({
    mutationFn: (id: string) => imagingApi.completeStudy(id),
    onSuccess: storeOrder,
  });
}

export function useSaveImagingReport() {
  const { storeOrder } = useImagingInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: ImagingReportPayload }) =>
      imagingApi.saveReport(id, payload),
    onSuccess: storeOrder,
  });
}

export function useFinalizeImagingReport() {
  const { storeOrder } = useImagingInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: ImagingReportPayload }) =>
      imagingApi.finalizeReport(id, payload),
    onSuccess: storeOrder,
  });
}

export function useRecordCriticalFinding() {
  const { storeOrder } = useImagingInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: CriticalFindingFlagPayload }) =>
      imagingApi.recordCriticalFinding(id, payload),
    onSuccess: storeOrder,
  });
}

export function useAcknowledgeCriticalFinding() {
  const { invalidateImaging } = useImagingInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload?: CriticalFindingAckPayload }) =>
      imagingApi.acknowledgeCritical(id, payload),
    onSuccess: invalidateImaging,
  });
}

export function useCancelImagingOrder() {
  const { storeOrder } = useImagingInvalidation();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => imagingApi.cancelOrder(id, reason),
    onSuccess: storeOrder,
  });
}

export function useCriticalImagingFindings(acknowledged?: boolean) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: [...imagingKeys.criticalFindings(hospitalId), acknowledged ?? "all"],
    queryFn: () => imagingApi.criticalFindings(acknowledged),
  });
}

export function usePatientImagingHistory(patientId?: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: imagingKeys.patientHistory(hospitalId, patientId ?? ""),
    queryFn: () => imagingApi.patientHistory(patientId!),
    enabled: Boolean(patientId),
  });
}

export function useImagingAuditEvents(params?: ImagingAuditEventListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: imagingKeys.auditEventList(hospitalId, params),
    queryFn: () => imagingApi.auditEvents(params),
  });
}
