"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  insuranceApi,
  type AuditEventListParams,
  type AuthorizationListParams,
  type ClaimListParams,
  type PolicyListParams,
  type ProviderListParams,
} from "@/lib/api/insurance";
import { useHospitalStore } from "@/store/hospital-store";
import { type Paginated } from "@/types/common";
import {
  type Claim,
  type ClaimPayload,
  type ClaimStatusPayload,
  type InsuranceAuthorization,
  type InsuranceAuthorizationPayload,
  type InsurancePolicy,
  type InsurancePolicyPayload,
  type InsuranceProvider,
  type InsuranceProviderPayload,
} from "@/types/insurance";

export const insuranceKeys = {
  all: (hospitalId?: string | null) => ["insurance", hospitalId ?? "global"] as const,
  dashboard: (hospitalId?: string | null) => [...insuranceKeys.all(hospitalId), "dashboard"] as const,
  providers: (hospitalId?: string | null) => [...insuranceKeys.all(hospitalId), "providers"] as const,
  providerList: (hospitalId: string | null | undefined, params?: ProviderListParams) =>
    [...insuranceKeys.providers(hospitalId), params ?? {}] as const,
  providerDetail: (hospitalId: string | null | undefined, id: string) =>
    [...insuranceKeys.providers(hospitalId), "detail", id] as const,
  policies: (hospitalId?: string | null) => [...insuranceKeys.all(hospitalId), "policies"] as const,
  policyList: (hospitalId: string | null | undefined, params?: PolicyListParams) =>
    [...insuranceKeys.policies(hospitalId), params ?? {}] as const,
  policyDetail: (hospitalId: string | null | undefined, id: string) =>
    [...insuranceKeys.policies(hospitalId), "detail", id] as const,
  authorizations: (hospitalId?: string | null) => [...insuranceKeys.all(hospitalId), "authorizations"] as const,
  authorizationList: (hospitalId: string | null | undefined, params?: AuthorizationListParams) =>
    [...insuranceKeys.authorizations(hospitalId), params ?? {}] as const,
  claims: (hospitalId?: string | null) => [...insuranceKeys.all(hospitalId), "claims"] as const,
  claimList: (hospitalId: string | null | undefined, params?: ClaimListParams) =>
    [...insuranceKeys.claims(hospitalId), params ?? {}] as const,
  claimDetail: (hospitalId: string | null | undefined, id: string) =>
    [...insuranceKeys.claims(hospitalId), "detail", id] as const,
  auditEvents: (hospitalId?: string | null) => [...insuranceKeys.all(hospitalId), "audit-events"] as const,
  auditEventList: (hospitalId: string | null | undefined, params?: AuditEventListParams) =>
    [...insuranceKeys.auditEvents(hospitalId), params ?? {}] as const,
};

function updateProviderInPage(
  page: Paginated<InsuranceProvider> | undefined,
  provider: InsuranceProvider,
) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === provider.id ? provider : item)),
  };
}

function updatePolicyInPage(
  page: Paginated<InsurancePolicy> | undefined,
  policy: InsurancePolicy,
) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === policy.id ? policy : item)),
  };
}

function updateAuthorizationInPage(
  page: Paginated<InsuranceAuthorization> | undefined,
  authorization: InsuranceAuthorization,
) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === authorization.id ? authorization : item)),
  };
}

function updateClaimInPage(page: Paginated<Claim> | undefined, claim: Claim) {
  if (!page) return page;
  return {
    ...page,
    data: page.data.map((item) => (item.id === claim.id ? claim : item)),
  };
}

export function useInsuranceDashboard() {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: insuranceKeys.dashboard(hospitalId),
    queryFn: insuranceApi.dashboard,
  });
}

export function useInsuranceProviders(params?: ProviderListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: insuranceKeys.providerList(hospitalId, params),
    queryFn: () => insuranceApi.listProviders(params),
  });
}

export function useInsuranceProvider(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: insuranceKeys.providerDetail(hospitalId, id),
    queryFn: () => insuranceApi.getProvider(id),
    enabled: Boolean(id),
  });
}

export function useCreateInsuranceProvider() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (payload: InsuranceProviderPayload) => insuranceApi.createProvider(payload),
    onSuccess: (provider) => {
      queryClient.invalidateQueries({ queryKey: insuranceKeys.providers(hospitalId) });
      queryClient.invalidateQueries({ queryKey: insuranceKeys.dashboard(hospitalId) });
      queryClient.setQueryData(insuranceKeys.providerDetail(hospitalId, provider.id), provider);
    },
  });
}

export function useUpdateInsuranceProvider() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<InsuranceProviderPayload> }) =>
      insuranceApi.updateProvider(id, payload),
    onSuccess: (provider) => {
      queryClient.setQueriesData<Paginated<InsuranceProvider>>(
        { queryKey: insuranceKeys.providers(hospitalId) },
        (page) => updateProviderInPage(page, provider),
      );
      queryClient.setQueryData(insuranceKeys.providerDetail(hospitalId, provider.id), provider);
      queryClient.invalidateQueries({ queryKey: insuranceKeys.dashboard(hospitalId) });
    },
  });
}

export function useDeactivateInsuranceProvider() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (id: string) => insuranceApi.deactivateProvider(id),
    onMutate: async (id) => {
      await queryClient.cancelQueries({ queryKey: insuranceKeys.providers(hospitalId) });
      const previous = queryClient.getQueriesData<Paginated<InsuranceProvider>>({
        queryKey: insuranceKeys.providers(hospitalId),
      });
      queryClient.setQueriesData<Paginated<InsuranceProvider>>(
        { queryKey: insuranceKeys.providers(hospitalId) },
        (page) => {
          if (!page) return page;
          return {
            ...page,
            data: page.data.map((provider) =>
              provider.id === id ? { ...provider, isActive: false } : provider,
            ),
          };
        },
      );
      return { previous };
    },
    onError: (_error, _id, context) => {
      context?.previous.forEach(([key, value]) => queryClient.setQueryData(key, value));
    },
    onSuccess: (provider) => {
      queryClient.setQueriesData<Paginated<InsuranceProvider>>(
        { queryKey: insuranceKeys.providers(hospitalId) },
        (page) => updateProviderInPage(page, provider),
      );
      queryClient.invalidateQueries({ queryKey: insuranceKeys.dashboard(hospitalId) });
    },
  });
}

export function useInsurancePolicies(params?: PolicyListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: insuranceKeys.policyList(hospitalId, params),
    queryFn: () => insuranceApi.listPolicies(params),
  });
}

export function useInsurancePolicy(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: insuranceKeys.policyDetail(hospitalId, id),
    queryFn: () => insuranceApi.getPolicy(id),
    enabled: Boolean(id),
  });
}

export function useCreateInsurancePolicy() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (payload: InsurancePolicyPayload) => insuranceApi.createPolicy(payload),
    onSuccess: (policy) => {
      queryClient.invalidateQueries({ queryKey: insuranceKeys.policies(hospitalId) });
      queryClient.invalidateQueries({ queryKey: insuranceKeys.dashboard(hospitalId) });
      queryClient.setQueryData(insuranceKeys.policyDetail(hospitalId, policy.id), policy);
    },
  });
}

export function useUpdateInsurancePolicy() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<InsurancePolicyPayload> }) =>
      insuranceApi.updatePolicy(id, payload),
    onSuccess: (policy) => {
      queryClient.setQueriesData<Paginated<InsurancePolicy>>(
        { queryKey: insuranceKeys.policies(hospitalId) },
        (page) => updatePolicyInPage(page, policy),
      );
      queryClient.setQueryData(insuranceKeys.policyDetail(hospitalId, policy.id), policy);
      queryClient.invalidateQueries({ queryKey: insuranceKeys.dashboard(hospitalId) });
    },
  });
}

export function useVerifyInsuranceEligibility() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (id: string) => insuranceApi.verifyEligibility(id),
    onSuccess: (_result, id) => {
      queryClient.invalidateQueries({ queryKey: insuranceKeys.policies(hospitalId) });
      queryClient.invalidateQueries({ queryKey: insuranceKeys.policyDetail(hospitalId, id) });
    },
  });
}

export function useInsuranceAuthorizations(params?: AuthorizationListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: insuranceKeys.authorizationList(hospitalId, params),
    queryFn: () => insuranceApi.listAuthorizations(params),
  });
}

export function useCreateInsuranceAuthorization() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (payload: InsuranceAuthorizationPayload) => insuranceApi.createAuthorization(payload),
    onSuccess: (authorization) => {
      queryClient.invalidateQueries({ queryKey: insuranceKeys.authorizations(hospitalId) });
      queryClient.setQueriesData<Paginated<InsuranceAuthorization>>(
        { queryKey: insuranceKeys.authorizations(hospitalId) },
        (page) => updateAuthorizationInPage(page, authorization),
      );
    },
  });
}

export function useInsuranceClaims(params?: ClaimListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: insuranceKeys.claimList(hospitalId, params),
    queryFn: () => insuranceApi.listClaims(params),
  });
}

export function useInsuranceClaim(id: string) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: insuranceKeys.claimDetail(hospitalId, id),
    queryFn: () => insuranceApi.getClaim(id),
    enabled: Boolean(id),
  });
}

export function useCreateInsuranceClaim() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (payload: ClaimPayload) => insuranceApi.createClaim(payload),
    onSuccess: (claim) => {
      queryClient.invalidateQueries({ queryKey: insuranceKeys.claims(hospitalId) });
      queryClient.invalidateQueries({ queryKey: insuranceKeys.dashboard(hospitalId) });
      queryClient.setQueryData(insuranceKeys.claimDetail(hospitalId, claim.id), claim);
    },
  });
}

export function useSubmitInsuranceClaim() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: (id: string) => insuranceApi.submitClaim(id),
    onSuccess: (claim) => {
      queryClient.setQueriesData<Paginated<Claim>>(
        { queryKey: insuranceKeys.claims(hospitalId) },
        (page) => updateClaimInPage(page, claim),
      );
      queryClient.setQueryData(insuranceKeys.claimDetail(hospitalId, claim.id), claim);
      queryClient.invalidateQueries({ queryKey: insuranceKeys.dashboard(hospitalId) });
    },
  });
}

export function useUpdateInsuranceClaimStatus() {
  const queryClient = useQueryClient();
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: ClaimStatusPayload }) =>
      insuranceApi.updateClaimStatus(id, payload),
    onMutate: async ({ id, payload }) => {
      await queryClient.cancelQueries({ queryKey: insuranceKeys.claims(hospitalId) });
      const previousLists = queryClient.getQueriesData<Paginated<Claim>>({
        queryKey: insuranceKeys.claims(hospitalId),
      });
      const previousDetail = queryClient.getQueryData<Claim>(
        insuranceKeys.claimDetail(hospitalId, id),
      );
      const patchClaim = (claim: Claim): Claim =>
        claim.id === id
          ? {
              ...claim,
              status: payload.status,
              denialReason: payload.denialReason ?? claim.denialReason,
              allowedAmount: payload.allowedAmount ?? claim.allowedAmount,
              payerPaidAmount: payload.payerPaidAmount ?? claim.payerPaidAmount,
              deductibleAmount: payload.deductibleAmount ?? claim.deductibleAmount,
              copayAmount: payload.copayAmount ?? claim.copayAmount,
              coinsuranceAmount: payload.coinsuranceAmount ?? claim.coinsuranceAmount,
            }
          : claim;
      queryClient.setQueriesData<Paginated<Claim>>(
        { queryKey: insuranceKeys.claims(hospitalId) },
        (page) => {
          if (!page) return page;
          return { ...page, data: page.data.map(patchClaim) };
        },
      );
      if (previousDetail) {
        queryClient.setQueryData(insuranceKeys.claimDetail(hospitalId, id), patchClaim(previousDetail));
      }
      return { previousLists, previousDetail };
    },
    onError: (_error, variables, context) => {
      context?.previousLists.forEach(([key, value]) => queryClient.setQueryData(key, value));
      if (context?.previousDetail) {
        queryClient.setQueryData(
          insuranceKeys.claimDetail(hospitalId, variables.id),
          context.previousDetail,
        );
      }
    },
    onSuccess: (claim) => {
      queryClient.setQueriesData<Paginated<Claim>>(
        { queryKey: insuranceKeys.claims(hospitalId) },
        (page) => updateClaimInPage(page, claim),
      );
      queryClient.setQueryData(insuranceKeys.claimDetail(hospitalId, claim.id), claim);
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: insuranceKeys.dashboard(hospitalId) });
    },
  });
}

export function useInsuranceAuditEvents(params?: AuditEventListParams) {
  const hospitalId = useHospitalStore((s) => s.current?.id);
  return useQuery({
    queryKey: insuranceKeys.auditEventList(hospitalId, params),
    queryFn: () => insuranceApi.listAuditEvents(params),
  });
}
