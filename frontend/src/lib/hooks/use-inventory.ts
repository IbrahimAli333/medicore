"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  inventoryApi,
  type InventoryItemListParams,
  type InventoryLocationListParams,
  type InventoryMovementListParams,
  type InventoryPurchaseOrderListParams,
  type InventoryStockListParams,
  type InventoryTransferListParams,
  type InventoryVendorListParams,
} from "@/lib/api/inventory";
import { useHospitalStore } from "@/store/hospital-store";
import {
  type InventoryAdjustPayload,
  type InventoryAllocatePayload,
  type InventoryConsumePayload,
  type InventoryItem,
  type InventoryItemPayload,
  type InventoryReceivePayload,
  type InventoryReturnPayload,
  type InventoryStockLocation,
  type InventoryStockLocationPayload,
  type InventoryStockTransfer,
  type InventoryStockTransferDecisionPayload,
  type InventoryStockTransferPayload,
  type InventoryTransferPayload,
  type InventoryVendorPayload,
  type PurchaseOrder,
  type PurchaseOrderPayload,
  type PurchaseOrderReceivePayload,
} from "@/types/inventory";

export const inventoryKeys = {
  all: (hospitalId?: string | null) => ["inventory", hospitalId ?? "global"] as const,
  dashboard: (hospitalId?: string | null) => [...inventoryKeys.all(hospitalId), "dashboard"] as const,
  departmentOptions: (hospitalId?: string | null) => [...inventoryKeys.all(hospitalId), "department-options"] as const,
  categories: (hospitalId?: string | null) => [...inventoryKeys.all(hospitalId), "categories"] as const,
  units: (hospitalId?: string | null) => [...inventoryKeys.all(hospitalId), "units"] as const,
  vendors: (hospitalId?: string | null) => [...inventoryKeys.all(hospitalId), "vendors"] as const,
  vendorList: (hospitalId: string | null | undefined, params?: InventoryVendorListParams) =>
    [...inventoryKeys.vendors(hospitalId), params ?? {}] as const,
  items: (hospitalId?: string | null) => [...inventoryKeys.all(hospitalId), "items"] as const,
  itemList: (hospitalId: string | null | undefined, params?: InventoryItemListParams) =>
    [...inventoryKeys.items(hospitalId), params ?? {}] as const,
  itemDetail: (hospitalId: string | null | undefined, id: string) =>
    [...inventoryKeys.items(hospitalId), "detail", id] as const,
  stock: (hospitalId?: string | null) => [...inventoryKeys.all(hospitalId), "stock"] as const,
  stockList: (hospitalId: string | null | undefined, params?: InventoryStockListParams) =>
    [...inventoryKeys.stock(hospitalId), params ?? {}] as const,
  stockDetail: (hospitalId: string | null | undefined, id: string) =>
    [...inventoryKeys.stock(hospitalId), "detail", id] as const,
  locations: (hospitalId?: string | null) => [...inventoryKeys.all(hospitalId), "locations"] as const,
  locationList: (hospitalId: string | null | undefined, params?: InventoryLocationListParams) =>
    [...inventoryKeys.locations(hospitalId), params ?? {}] as const,
  locationDetail: (hospitalId: string | null | undefined, id: string) =>
    [...inventoryKeys.locations(hospitalId), "detail", id] as const,
  locationStock: (hospitalId: string | null | undefined, id: string, params?: InventoryStockListParams) =>
    [...inventoryKeys.locations(hospitalId), "stock", id, params ?? {}] as const,
  movements: (hospitalId?: string | null) => [...inventoryKeys.all(hospitalId), "movements"] as const,
  movementList: (hospitalId: string | null | undefined, params?: InventoryMovementListParams) =>
    [...inventoryKeys.movements(hospitalId), params ?? {}] as const,
  transfers: (hospitalId?: string | null) => [...inventoryKeys.all(hospitalId), "transfers"] as const,
  transferList: (hospitalId: string | null | undefined, params?: InventoryTransferListParams) =>
    [...inventoryKeys.transfers(hospitalId), params ?? {}] as const,
  transferDetail: (hospitalId: string | null | undefined, id: string) =>
    [...inventoryKeys.transfers(hospitalId), "detail", id] as const,
  purchaseOrders: (hospitalId?: string | null) => [...inventoryKeys.all(hospitalId), "purchase-orders"] as const,
  purchaseOrderList: (hospitalId: string | null | undefined, params?: InventoryPurchaseOrderListParams) =>
    [...inventoryKeys.purchaseOrders(hospitalId), params ?? {}] as const,
  purchaseOrderDetail: (hospitalId: string | null | undefined, id: string) =>
    [...inventoryKeys.purchaseOrders(hospitalId), "detail", id] as const,
};

export function useInventoryDepartmentOptions() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.departmentOptions(hospitalId),
    queryFn: inventoryApi.departmentOptions,
  });
}

function useInventoryInvalidation() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return {
    hospitalId,
    queryClient,
    invalidateInventory: () => queryClient.invalidateQueries({ queryKey: inventoryKeys.all(hospitalId) }),
    storeItem: (item: InventoryItem) => {
      queryClient.setQueryData(inventoryKeys.itemDetail(hospitalId, item.id), item);
      queryClient.invalidateQueries({ queryKey: inventoryKeys.items(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.dashboard(hospitalId) });
    },
    storePurchaseOrder: (order: PurchaseOrder) => {
      queryClient.setQueryData(inventoryKeys.purchaseOrderDetail(hospitalId, order.id), order);
      queryClient.invalidateQueries({ queryKey: inventoryKeys.purchaseOrders(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.stock(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.movements(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.dashboard(hospitalId) });
    },
    storeLocation: (location: InventoryStockLocation) => {
      queryClient.setQueryData(inventoryKeys.locationDetail(hospitalId, location.id), location);
      queryClient.invalidateQueries({ queryKey: inventoryKeys.locations(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.stock(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.dashboard(hospitalId) });
    },
    storeTransfer: (transfer: InventoryStockTransfer) => {
      queryClient.setQueryData(inventoryKeys.transferDetail(hospitalId, transfer.id), transfer);
      queryClient.invalidateQueries({ queryKey: inventoryKeys.transfers(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.locations(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.stock(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.movements(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.dashboard(hospitalId) });
    },
  };
}

export function useInventoryDashboard() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.dashboard(hospitalId),
    queryFn: inventoryApi.dashboard,
  });
}

export function useInventoryCategories() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.categories(hospitalId),
    queryFn: () => inventoryApi.categories({ pageSize: 200, isActive: true }),
  });
}

export function useInventoryUnits() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.units(hospitalId),
    queryFn: () => inventoryApi.units({ pageSize: 200, isActive: true }),
  });
}

export function useInventoryVendors(params?: InventoryVendorListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.vendorList(hospitalId, params),
    queryFn: () => inventoryApi.vendors(params),
  });
}

export function useCreateInventoryVendor() {
  const { hospitalId, queryClient } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (payload: InventoryVendorPayload) => inventoryApi.createVendor(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: inventoryKeys.vendors(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.dashboard(hospitalId) });
    },
  });
}

export function useUpdateInventoryVendor() {
  const { hospitalId, queryClient } = useInventoryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: InventoryVendorPayload }) =>
      inventoryApi.updateVendor(id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: inventoryKeys.vendors(hospitalId) });
      queryClient.invalidateQueries({ queryKey: inventoryKeys.dashboard(hospitalId) });
    },
  });
}

export function useInventoryItems(params?: InventoryItemListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.itemList(hospitalId, params),
    queryFn: () => inventoryApi.items(params),
  });
}

export function useInventoryItem(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.itemDetail(hospitalId, id),
    queryFn: () => inventoryApi.getItem(id),
    enabled: Boolean(id),
  });
}

export function useCreateInventoryItem() {
  const { storeItem } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (payload: InventoryItemPayload) => inventoryApi.createItem(payload),
    onSuccess: storeItem,
  });
}

export function useUpdateInventoryItem() {
  const { storeItem } = useInventoryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: InventoryItemPayload }) => inventoryApi.updateItem(id, payload),
    onSuccess: storeItem,
  });
}

export function useDeactivateInventoryItem() {
  const { storeItem } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (id: string) => inventoryApi.deactivateItem(id),
    onSuccess: storeItem,
  });
}

export function useInventoryStock(params?: InventoryStockListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.stockList(hospitalId, params),
    queryFn: () => inventoryApi.stock(params),
  });
}

export function useInventoryStockLot(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.stockDetail(hospitalId, id),
    queryFn: () => inventoryApi.stockLot(id),
    enabled: Boolean(id),
  });
}

export function useInventoryLocations(params?: InventoryLocationListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.locationList(hospitalId, params),
    queryFn: () => inventoryApi.locations(params),
  });
}

export function useInventoryLocation(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.locationDetail(hospitalId, id),
    queryFn: () => inventoryApi.location(id),
    enabled: Boolean(id),
  });
}

export function useInventoryLocationStock(id: string, params?: InventoryStockListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.locationStock(hospitalId, id, params),
    queryFn: () => inventoryApi.locationStock(id, params),
    enabled: Boolean(id),
  });
}

export function useCreateInventoryLocation() {
  const { storeLocation } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (payload: InventoryStockLocationPayload) => inventoryApi.createLocation(payload),
    onSuccess: storeLocation,
  });
}

export function useUpdateInventoryLocation() {
  const { storeLocation } = useInventoryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: InventoryStockLocationPayload }) =>
      inventoryApi.updateLocation(id, payload),
    onSuccess: storeLocation,
  });
}

export function useInventoryMovements(params?: InventoryMovementListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.movementList(hospitalId, params),
    queryFn: () => inventoryApi.movements(params),
  });
}

export function useInventoryTransfers(params?: InventoryTransferListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.transferList(hospitalId, params),
    queryFn: () => inventoryApi.transfers(params),
  });
}

export function useInventoryTransfer(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.transferDetail(hospitalId, id),
    queryFn: () => inventoryApi.transferDetail(id),
    enabled: Boolean(id),
  });
}

export function useCreateInventoryStockTransfer() {
  const { storeTransfer } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (payload: InventoryStockTransferPayload) => inventoryApi.createTransfer(payload),
    onSuccess: storeTransfer,
  });
}

export function useRequestInventoryStockTransfer() {
  const { storeTransfer } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (id: string) => inventoryApi.requestTransfer(id),
    onSuccess: storeTransfer,
  });
}

export function useApproveInventoryStockTransfer() {
  const { storeTransfer } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (id: string) => inventoryApi.approveTransfer(id),
    onSuccess: storeTransfer,
  });
}

export function useRejectInventoryStockTransfer() {
  const { storeTransfer } = useInventoryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload?: InventoryStockTransferDecisionPayload }) =>
      inventoryApi.rejectTransfer(id, payload),
    onSuccess: storeTransfer,
  });
}

export function useDispatchInventoryStockTransfer() {
  const { storeTransfer } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (id: string) => inventoryApi.dispatchTransfer(id),
    onSuccess: storeTransfer,
  });
}

export function useCompleteInventoryStockTransfer() {
  const { storeTransfer } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (id: string) => inventoryApi.completeTransfer(id),
    onSuccess: storeTransfer,
  });
}

export function useCancelInventoryStockTransfer() {
  const { storeTransfer } = useInventoryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload?: InventoryStockTransferDecisionPayload }) =>
      inventoryApi.cancelTransfer(id, payload),
    onSuccess: storeTransfer,
  });
}

export function useReceiveInventory() {
  const { invalidateInventory } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (payload: InventoryReceivePayload) => inventoryApi.receive(payload),
    onSuccess: invalidateInventory,
  });
}

export function useTransferInventory() {
  const { invalidateInventory } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (payload: InventoryTransferPayload) => inventoryApi.transfer(payload),
    onSuccess: invalidateInventory,
  });
}

export function useAllocateInventory() {
  const { invalidateInventory } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (payload: InventoryAllocatePayload) => inventoryApi.allocate(payload),
    onSuccess: invalidateInventory,
  });
}

export function useConsumeInventory() {
  const { invalidateInventory } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (payload: InventoryConsumePayload) => inventoryApi.consume(payload),
    onSuccess: invalidateInventory,
  });
}

export function useReturnInventory() {
  const { invalidateInventory } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (payload: InventoryReturnPayload) => inventoryApi.returnStock(payload),
    onSuccess: invalidateInventory,
  });
}

export function useAdjustInventory() {
  const { invalidateInventory } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (payload: InventoryAdjustPayload) => inventoryApi.adjust(payload),
    onSuccess: invalidateInventory,
  });
}

export function useQuarantineExpiredInventory() {
  const { invalidateInventory } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (before?: string) => inventoryApi.quarantineExpired(before),
    onSuccess: invalidateInventory,
  });
}

export function usePurchaseOrders(params?: InventoryPurchaseOrderListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.purchaseOrderList(hospitalId, params),
    queryFn: () => inventoryApi.purchaseOrders(params),
  });
}

export function usePurchaseOrder(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: inventoryKeys.purchaseOrderDetail(hospitalId, id),
    queryFn: () => inventoryApi.purchaseOrder(id),
    enabled: Boolean(id),
  });
}

export function useCreatePurchaseOrder() {
  const { storePurchaseOrder } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (payload: PurchaseOrderPayload) => inventoryApi.createPurchaseOrder(payload),
    onSuccess: storePurchaseOrder,
  });
}

export function useSubmitPurchaseOrder() {
  const { storePurchaseOrder } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (id: string) => inventoryApi.submitPurchaseOrder(id),
    onSuccess: storePurchaseOrder,
  });
}

export function useApprovePurchaseOrder() {
  const { storePurchaseOrder } = useInventoryInvalidation();
  return useMutation({
    mutationFn: (id: string) => inventoryApi.approvePurchaseOrder(id),
    onSuccess: storePurchaseOrder,
  });
}

export function useReceivePurchaseOrder() {
  const { storePurchaseOrder } = useInventoryInvalidation();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: PurchaseOrderReceivePayload }) =>
      inventoryApi.receivePurchaseOrder(id, payload),
    onSuccess: storePurchaseOrder,
  });
}

export function useCancelPurchaseOrder() {
  const { storePurchaseOrder } = useInventoryInvalidation();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => inventoryApi.cancelPurchaseOrder(id, reason),
    onSuccess: storePurchaseOrder,
  });
}
