"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  laboratoryApi,
  type LabAuditEventListParams,
  type LabCatalogListParams,
  type LabOrderListParams,
} from "@/lib/api/laboratory";
import { useHospitalStore } from "@/store/hospital-store";
import {
  type LabCatalogPayload,
  type LabCriticalAcknowledgePayload,
  type LabOrder,
  type LabOrderCreatePayload,
  type LabOrderUpdatePayload,
  type LabResultEntryPayload,
  type LabSpecimenCollectPayload,
  type LabSpecimenReceivePayload,
} from "@/types/laboratory";
import { type Paginated } from "@/types/common";

export const laboratoryKeys = {
  all: (hospitalId?: string | null) => ["laboratory", hospitalId ?? "global"] as const,
  dashboard: (hospitalId?: string | null) => [...laboratoryKeys.all(hospitalId), "dashboard"] as const,
  catalog: (hospitalId?: string | null) => [...laboratoryKeys.all(hospitalId), "catalog"] as const,
  catalogList: (hospitalId: string | null | undefined, params?: LabCatalogListParams) =>
    [...laboratoryKeys.catalog(hospitalId), params ?? {}] as const,
  orders: (hospitalId?: string | null) => [...laboratoryKeys.all(hospitalId), "orders"] as const,
  orderList: (hospitalId: string | null | undefined, params?: LabOrderListParams) =>
    [...laboratoryKeys.orders(hospitalId), params ?? {}] as const,
  orderDetail: (hospitalId: string | null | undefined, id: string) =>
    [...laboratoryKeys.orders(hospitalId), "detail", id] as const,
  criticalResults: (hospitalId?: string | null) => [...laboratoryKeys.all(hospitalId), "critical-results"] as const,
  patientHistory: (hospitalId: string | null | undefined, patientId: string) =>
    [...laboratoryKeys.all(hospitalId), "patients", patientId, "history"] as const,
  auditEvents: (hospitalId?: string | null) => [...laboratoryKeys.all(hospitalId), "audit-events"] as const,
  auditEventList: (hospitalId: string | null | undefined, params?: LabAuditEventListParams) =>
    [...laboratoryKeys.auditEvents(hospitalId), params ?? {}] as const,
};

function updateOrderInPage(page: Paginated<LabOrder> | undefined, order: LabOrder) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === order.id ? order : item)),
  };
}

function useLabInvalidation() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return {
    hospitalId,
    queryClient,
    invalidateLab: () => {
      queryClient.invalidateQueries({ queryKey: laboratoryKeys.all(hospitalId) });
    },
    storeOrder: (order: LabOrder) => {
      queryClient.setQueriesData<Paginated<LabOrder>>(
        { queryKey: laboratoryKeys.orders(hospitalId) },
        (page) => updateOrderInPage(page, order),
      );
      queryClient.setQueryData(laboratoryKeys.orderDetail(hospitalId, order.id), order);
      queryClient.invalidateQueries({ queryKey: laboratoryKeys.dashboard(hospitalId) });
      queryClient.invalidateQueries({ queryKey: laboratoryKeys.criticalResults(hospitalId) });
      queryClient.invalidateQueries({ queryKey: laboratoryKeys.patientHistory(hospitalId, order.patientId) });
    },
  };
}

export function useLabDashboard() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: laboratoryKeys.dashboard(hospitalId),
    queryFn: laboratoryApi.dashboard,
  });
}

export function useLabCatalog(params?: LabCatalogListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: laboratoryKeys.catalogList(hospitalId, params),
    queryFn: () => laboratoryApi.listCatalog(params),
  });
}

export function useCreateLabCatalogItem() {
  const { hospitalId, queryClient } = useLabInvalidation();
  return useMutation({
    mutationFn: (payload: LabCatalogPayload) => laboratoryApi.createCatalogItem(payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: laboratoryKeys.catalog(hospitalId) }),
  });
}

export function useLabOrders(params?: LabOrderListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: laboratoryKeys.orderList(hospitalId, params),
    queryFn: () => laboratoryApi.listOrders(params),
  });
}

export function useLabOrder(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: laboratoryKeys.orderDetail(hospitalId, id),
    queryFn: () => laboratoryApi.getOrder(id),
    enabled: Boolean(id),
  });
}

export function useCreateLabOrder() {
  const { hospitalId, queryClient } = useLabInvalidation();
  return useMutation({
    mutationFn: (payload: LabOrderCreatePayload) => laboratoryApi.createOrder(payload),
    onSuccess: (order) => {
      queryClient.invalidateQueries({ queryKey: laboratoryKeys.orders(hospitalId) });
      queryClient.invalidateQueries({ queryKey: laboratoryKeys.dashboard(hospitalId) });
      queryClient.setQueryData(laboratoryKeys.orderDetail(hospitalId, order.id), order);
    },
  });
}

export function useUpdateLabOrder() {
  const { storeOrder } = useLabInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: LabOrderUpdatePayload }) =>
      laboratoryApi.updateOrder(id, payload),
    onSuccess: storeOrder,
  });
}

export function useCollectLabSpecimen() {
  const { storeOrder } = useLabInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: LabSpecimenCollectPayload }) =>
      laboratoryApi.collectSpecimen(id, payload),
    onSuccess: storeOrder,
  });
}

export function useReceiveLabSpecimen() {
  const { storeOrder } = useLabInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload?: LabSpecimenReceivePayload }) =>
      laboratoryApi.receiveSpecimen(id, payload),
    onSuccess: storeOrder,
  });
}

export function useProcessLabOrder() {
  const { storeOrder } = useLabInvalidation();
  return useMutation({
    mutationFn: (id: string) => laboratoryApi.startProcessing(id),
    onSuccess: storeOrder,
  });
}

export function useEnterLabResults() {
  const { storeOrder } = useLabInvalidation();
  return useMutation({
    mutationFn: ({ id, results }: { id: string; results: LabResultEntryPayload[] }) =>
      laboratoryApi.enterResults(id, results),
    onSuccess: storeOrder,
  });
}

export function useAcknowledgeCriticalResult() {
  const { invalidateLab } = useLabInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: LabCriticalAcknowledgePayload }) =>
      laboratoryApi.acknowledgeCritical(id, payload),
    onSuccess: invalidateLab,
  });
}

export function useVerifyLabOrder() {
  const { storeOrder } = useLabInvalidation();
  return useMutation({
    mutationFn: (id: string) => laboratoryApi.verifyOrder(id),
    onSuccess: storeOrder,
  });
}

export function useCancelLabOrder() {
  const { storeOrder } = useLabInvalidation();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => laboratoryApi.cancelOrder(id, reason),
    onSuccess: storeOrder,
  });
}

export function useCriticalLabResults() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: laboratoryKeys.criticalResults(hospitalId),
    queryFn: laboratoryApi.criticalResults,
  });
}

export function usePatientLabHistory(patientId?: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: laboratoryKeys.patientHistory(hospitalId, patientId ?? ""),
    queryFn: () => laboratoryApi.patientHistory(patientId!),
    enabled: Boolean(patientId),
  });
}

export function useLabAuditEvents(params?: LabAuditEventListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: laboratoryKeys.auditEventList(hospitalId, params),
    queryFn: () => laboratoryApi.auditEvents(params),
  });
}

