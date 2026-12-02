"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  pharmacyApi,
  type PharmacyAuditEventListParams,
  type PharmacyCatalogListParams,
  type PharmacyOrderListParams,
  type PharmacyWarningListParams,
} from "@/lib/api/pharmacy";
import { useHospitalStore } from "@/store/hospital-store";
import { type Paginated } from "@/types/common";
import {
  type MedicationCatalogItem,
  type MedicationCatalogPayload,
  type MedicationOrder,
  type MedicationOrderCreatePayload,
  type MedicationOrderUpdatePayload,
  type PharmacyAdministrationPayload,
  type PharmacyDispensePayload,
  type PharmacyWarningAckPayload,
} from "@/types/pharmacy";

export const pharmacyKeys = {
  all: (hospitalId?: string | null) => ["pharmacy", hospitalId ?? "global"] as const,
  dashboard: (hospitalId?: string | null) => [...pharmacyKeys.all(hospitalId), "dashboard"] as const,
  catalog: (hospitalId?: string | null) => [...pharmacyKeys.all(hospitalId), "catalog"] as const,
  catalogList: (hospitalId: string | null | undefined, params?: PharmacyCatalogListParams) =>
    [...pharmacyKeys.catalog(hospitalId), params ?? {}] as const,
  catalogDetail: (hospitalId: string | null | undefined, id: string) =>
    [...pharmacyKeys.catalog(hospitalId), "detail", id] as const,
  orders: (hospitalId?: string | null) => [...pharmacyKeys.all(hospitalId), "orders"] as const,
  orderList: (hospitalId: string | null | undefined, params?: PharmacyOrderListParams) =>
    [...pharmacyKeys.orders(hospitalId), params ?? {}] as const,
  orderDetail: (hospitalId: string | null | undefined, id: string) =>
    [...pharmacyKeys.orders(hospitalId), "detail", id] as const,
  warnings: (hospitalId?: string | null) => [...pharmacyKeys.all(hospitalId), "warnings"] as const,
  warningList: (hospitalId: string | null | undefined, params?: PharmacyWarningListParams) =>
    [...pharmacyKeys.warnings(hospitalId), params ?? {}] as const,
  patientHistory: (hospitalId: string | null | undefined, patientId: string) =>
    [...pharmacyKeys.all(hospitalId), "patients", patientId, "history"] as const,
  auditEvents: (hospitalId?: string | null) => [...pharmacyKeys.all(hospitalId), "audit-events"] as const,
  auditEventList: (hospitalId: string | null | undefined, params?: PharmacyAuditEventListParams) =>
    [...pharmacyKeys.auditEvents(hospitalId), params ?? {}] as const,
};

function updateOrderInPage(page: Paginated<MedicationOrder> | undefined, order: MedicationOrder) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === order.id ? order : item)),
  };
}

function updateCatalogInPage(page: Paginated<MedicationCatalogItem> | undefined, item: MedicationCatalogItem) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((row) => (row.id === item.id ? item : row)),
  };
}

function usePharmacyInvalidation() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return {
    hospitalId,
    queryClient,
    invalidatePharmacy: () => {
      queryClient.invalidateQueries({ queryKey: pharmacyKeys.all(hospitalId) });
    },
    storeOrder: (order: MedicationOrder) => {
      queryClient.setQueriesData<Paginated<MedicationOrder>>(
        { queryKey: pharmacyKeys.orders(hospitalId) },
        (page) => updateOrderInPage(page, order),
      );
      queryClient.setQueryData(pharmacyKeys.orderDetail(hospitalId, order.id), order);
      queryClient.invalidateQueries({ queryKey: pharmacyKeys.dashboard(hospitalId) });
      queryClient.invalidateQueries({ queryKey: pharmacyKeys.warnings(hospitalId) });
      queryClient.invalidateQueries({ queryKey: pharmacyKeys.patientHistory(hospitalId, order.patientId) });
    },
  };
}

export function usePharmacyDashboard() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: pharmacyKeys.dashboard(hospitalId),
    queryFn: pharmacyApi.dashboard,
  });
}

export function useMedicationCatalog(params?: PharmacyCatalogListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: pharmacyKeys.catalogList(hospitalId, params),
    queryFn: () => pharmacyApi.listCatalog(params),
  });
}

export function useMedicationCatalogItem(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: pharmacyKeys.catalogDetail(hospitalId, id),
    queryFn: () => pharmacyApi.getCatalogItem(id),
    enabled: Boolean(id),
  });
}

export function useCreateMedicationCatalogItem() {
  const { hospitalId, queryClient } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: (payload: MedicationCatalogPayload) => pharmacyApi.createCatalogItem(payload),
    onSuccess: (item) => {
      queryClient.invalidateQueries({ queryKey: pharmacyKeys.catalog(hospitalId) });
      queryClient.setQueryData(pharmacyKeys.catalogDetail(hospitalId, item.id), item);
    },
  });
}

export function useUpdateMedicationCatalogItem() {
  const { hospitalId, queryClient } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: MedicationCatalogPayload }) =>
      pharmacyApi.updateCatalogItem(id, payload),
    onSuccess: (item) => {
      queryClient.setQueriesData<Paginated<MedicationCatalogItem>>(
        { queryKey: pharmacyKeys.catalog(hospitalId) },
        (page) => updateCatalogInPage(page, item),
      );
      queryClient.setQueryData(pharmacyKeys.catalogDetail(hospitalId, item.id), item);
    },
  });
}

export function useDeactivateMedicationCatalogItem() {
  const { hospitalId, queryClient } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: (id: string) => pharmacyApi.deactivateCatalogItem(id),
    onSuccess: (item) => {
      queryClient.invalidateQueries({ queryKey: pharmacyKeys.catalog(hospitalId) });
      queryClient.setQueryData(pharmacyKeys.catalogDetail(hospitalId, item.id), item);
    },
  });
}

export function usePharmacyOrders(params?: PharmacyOrderListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: pharmacyKeys.orderList(hospitalId, params),
    queryFn: () => pharmacyApi.listOrders(params),
  });
}

export function usePharmacyOrder(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: pharmacyKeys.orderDetail(hospitalId, id),
    queryFn: () => pharmacyApi.getOrder(id),
    enabled: Boolean(id),
  });
}

export function useCreatePharmacyOrder() {
  const { hospitalId, queryClient } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: (payload: MedicationOrderCreatePayload) => pharmacyApi.createOrder(payload),
    onSuccess: (order) => {
      queryClient.invalidateQueries({ queryKey: pharmacyKeys.orders(hospitalId) });
      queryClient.invalidateQueries({ queryKey: pharmacyKeys.dashboard(hospitalId) });
      queryClient.invalidateQueries({ queryKey: pharmacyKeys.warnings(hospitalId) });
      queryClient.setQueryData(pharmacyKeys.orderDetail(hospitalId, order.id), order);
    },
  });
}

export function useUpdatePharmacyOrder() {
  const { storeOrder } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: MedicationOrderUpdatePayload }) =>
      pharmacyApi.updateOrder(id, payload),
    onSuccess: storeOrder,
  });
}

export function useVerifyPharmacyOrder() {
  const { storeOrder } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: ({ id, notes }: { id: string; notes?: string }) => pharmacyApi.verifyOrder(id, notes),
    onSuccess: storeOrder,
  });
}

export function useStartPharmacyDispense() {
  const { storeOrder } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: ({ id, notes }: { id: string; notes?: string }) => pharmacyApi.startDispense(id, notes),
    onSuccess: storeOrder,
  });
}

export function useDispensePharmacyOrder() {
  const { storeOrder } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: PharmacyDispensePayload }) =>
      pharmacyApi.dispenseOrder(id, payload),
    onSuccess: storeOrder,
  });
}

export function useRefillPharmacyOrder() {
  const { storeOrder } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: PharmacyDispensePayload }) =>
      pharmacyApi.refillOrder(id, payload),
    onSuccess: storeOrder,
  });
}

export function useAdministerPharmacyOrder() {
  const { storeOrder } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: PharmacyAdministrationPayload }) =>
      pharmacyApi.administerOrder(id, payload),
    onSuccess: storeOrder,
  });
}

export function useCancelPharmacyOrder() {
  const { storeOrder } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => pharmacyApi.cancelOrder(id, reason),
    onSuccess: storeOrder,
  });
}

export function useExpirePharmacyOrder() {
  const { storeOrder } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: (id: string) => pharmacyApi.expireOrder(id),
    onSuccess: storeOrder,
  });
}

export function usePharmacyWarnings(params?: PharmacyWarningListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: pharmacyKeys.warningList(hospitalId, params),
    queryFn: () => pharmacyApi.warnings(params),
  });
}

export function useAcknowledgePharmacyWarning() {
  const { invalidatePharmacy } = usePharmacyInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload?: PharmacyWarningAckPayload }) =>
      pharmacyApi.acknowledgeWarning(id, payload),
    onSuccess: invalidatePharmacy,
  });
}

export function usePatientMedicationHistory(patientId?: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: pharmacyKeys.patientHistory(hospitalId, patientId ?? ""),
    queryFn: () => pharmacyApi.patientHistory(patientId!),
    enabled: Boolean(patientId),
  });
}

export function usePharmacyAuditEvents(params?: PharmacyAuditEventListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: pharmacyKeys.auditEventList(hospitalId, params),
    queryFn: () => pharmacyApi.auditEvents(params),
  });
}
