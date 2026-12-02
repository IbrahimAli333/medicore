"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  billingApi,
  type BillingAuditEventListParams,
  type BillingInvoiceListParams,
  type BillingPaymentListParams,
} from "@/lib/api/billing";
import { useHospitalStore } from "@/store/hospital-store";
import { type BillingInvoice, type BillingInvoiceFromVisitPayload, type BillingLineItemPayload, type BillingPaymentPayload } from "@/types/billing";
import { type Paginated } from "@/types/common";

export const billingKeys = {
  all: (hospitalId?: string | null) => ["billing", hospitalId ?? "global"] as const,
  dashboard: (hospitalId?: string | null) => [...billingKeys.all(hospitalId), "dashboard"] as const,
  invoices: (hospitalId?: string | null) => [...billingKeys.all(hospitalId), "invoices"] as const,
  invoiceList: (hospitalId: string | null | undefined, params?: BillingInvoiceListParams) =>
    [...billingKeys.invoices(hospitalId), params ?? {}] as const,
  invoiceDetail: (hospitalId: string | null | undefined, id: string) =>
    [...billingKeys.invoices(hospitalId), "detail", id] as const,
  payments: (hospitalId?: string | null) => [...billingKeys.all(hospitalId), "payments"] as const,
  paymentList: (hospitalId: string | null | undefined, params?: BillingPaymentListParams) =>
    [...billingKeys.payments(hospitalId), params ?? {}] as const,
  auditEvents: (hospitalId?: string | null) => [...billingKeys.all(hospitalId), "audit-events"] as const,
  priceOptions: (hospitalId: string | null | undefined, serviceDate: string) =>
    [...billingKeys.all(hospitalId), "price-options", serviceDate] as const,
  auditEventList: (hospitalId: string | null | undefined, params?: BillingAuditEventListParams) =>
    [...billingKeys.auditEvents(hospitalId), params ?? {}] as const,
};

export function useBillingPriceOptions(serviceDate: string, enabled = true) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: billingKeys.priceOptions(hospitalId, serviceDate),
    queryFn: () => billingApi.listPriceOptions(serviceDate),
    enabled: enabled && Boolean(serviceDate),
  });
}

function updateInvoiceInPage(page: Paginated<BillingInvoice> | undefined, invoice: BillingInvoice) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === invoice.id ? invoice : item)),
  };
}

export function useBillingDashboard() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: billingKeys.dashboard(hospitalId),
    queryFn: billingApi.dashboard,
  });
}

export function useBillingInvoices(params?: BillingInvoiceListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: billingKeys.invoiceList(hospitalId, params),
    queryFn: () => billingApi.listInvoices(params),
  });
}

export function useBillingInvoice(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: billingKeys.invoiceDetail(hospitalId, id),
    queryFn: () => billingApi.getInvoice(id),
    enabled: Boolean(id),
  });
}

export function useCreateInvoiceFromVisit() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ visitId, payload }: { visitId: string; payload: BillingInvoiceFromVisitPayload }) =>
      billingApi.createInvoiceFromVisit(visitId, payload),
    onSuccess: (invoice) => {
      queryClient.invalidateQueries({ queryKey: billingKeys.invoices(hospitalId) });
      queryClient.invalidateQueries({ queryKey: billingKeys.dashboard(hospitalId) });
      queryClient.setQueryData(billingKeys.invoiceDetail(hospitalId, invoice.id), invoice);
    },
  });
}

export function useIssueBillingInvoice() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (id: string) => billingApi.issueInvoice(id),
    onSuccess: (invoice) => {
      queryClient.setQueriesData<Paginated<BillingInvoice>>(
        { queryKey: billingKeys.invoices(hospitalId) },
        (page) => updateInvoiceInPage(page, invoice),
      );
      queryClient.setQueryData(billingKeys.invoiceDetail(hospitalId, invoice.id), invoice);
      queryClient.invalidateQueries({ queryKey: billingKeys.dashboard(hospitalId) });
    },
  });
}

export function useVoidBillingInvoice() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason?: string }) => billingApi.voidInvoice(id, reason),
    onSuccess: (invoice) => {
      queryClient.setQueriesData<Paginated<BillingInvoice>>(
        { queryKey: billingKeys.invoices(hospitalId) },
        (page) => updateInvoiceInPage(page, invoice),
      );
      queryClient.setQueryData(billingKeys.invoiceDetail(hospitalId, invoice.id), invoice);
      queryClient.invalidateQueries({ queryKey: billingKeys.dashboard(hospitalId) });
    },
  });
}

export function useCreateBillingLineItem() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ invoiceId, payload }: { invoiceId: string; payload: BillingLineItemPayload }) =>
      billingApi.createLineItem(invoiceId, payload),
    onSuccess: (invoice) => {
      queryClient.setQueriesData<Paginated<BillingInvoice>>(
        { queryKey: billingKeys.invoices(hospitalId) },
        (page) => updateInvoiceInPage(page, invoice),
      );
      queryClient.setQueryData(billingKeys.invoiceDetail(hospitalId, invoice.id), invoice);
      queryClient.invalidateQueries({ queryKey: billingKeys.dashboard(hospitalId) });
    },
  });
}

export function useRecordBillingPayment() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ invoiceId, payload }: { invoiceId: string; payload: BillingPaymentPayload }) =>
      billingApi.recordPayment(invoiceId, payload),
    onSuccess: (invoice) => {
      queryClient.setQueriesData<Paginated<BillingInvoice>>(
        { queryKey: billingKeys.invoices(hospitalId) },
        (page) => updateInvoiceInPage(page, invoice),
      );
      queryClient.setQueryData(billingKeys.invoiceDetail(hospitalId, invoice.id), invoice);
      queryClient.invalidateQueries({ queryKey: billingKeys.dashboard(hospitalId) });
      queryClient.invalidateQueries({ queryKey: billingKeys.payments(hospitalId) });
    },
  });
}

export function useVoidBillingPayment() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason?: string }) => billingApi.voidPayment(id, reason),
    onSuccess: (invoice) => {
      queryClient.setQueryData(billingKeys.invoiceDetail(hospitalId, invoice.id), invoice);
      queryClient.invalidateQueries({ queryKey: billingKeys.all(hospitalId) });
    },
  });
}

export function useRefundBillingPayment() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, amount, notes }: { id: string; amount: number; notes?: string }) =>
      billingApi.refundPayment(id, amount, notes),
    onSuccess: (invoice) => {
      queryClient.setQueryData(billingKeys.invoiceDetail(hospitalId, invoice.id), invoice);
      queryClient.invalidateQueries({ queryKey: billingKeys.all(hospitalId) });
    },
  });
}

export function useBillingPayments(params?: BillingPaymentListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: billingKeys.paymentList(hospitalId, params),
    queryFn: () => billingApi.listPayments(params),
  });
}

export function useBillingAuditEvents(params?: BillingAuditEventListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: billingKeys.auditEventList(hospitalId, params),
    queryFn: () => billingApi.listAuditEvents(params),
  });
}
