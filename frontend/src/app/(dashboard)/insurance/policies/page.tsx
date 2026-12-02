"use client";

import { CheckCircle2, FilePlus2, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import {
  ELIGIBILITY_STATUS_LABEL_KEY,
  EligibilityStatusBadge,
  PolicyStatusBadge,
} from "@/components/insurance/claim-status-badge";
import { PolicyForm } from "@/components/insurance/policy-form";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { DataTable, type Column } from "@/components/shared/data-table";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetBody,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useDebounce } from "@/lib/hooks/use-debounce";
import {
  useCreateInsurancePolicy,
  useInsurancePolicies,
  useInsuranceProviders,
  useVerifyInsuranceEligibility,
} from "@/lib/hooks/use-insurance";
import { usePatients } from "@/lib/hooks/use-patients";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { formatDate } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type InsurancePolicy, type InsurancePolicyPayload } from "@/types/insurance";

export default function InsurancePoliciesPage() {
  const { t } = useI18n();
  const [filters, setFilters, resetFilters] = useUrlState({
    q: "",
    status: "all",
    eligibility: "all",
  });
  const debouncedSearch = useDebounce(filters.q, 250);
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const userRole = useAuthStore((s) => s.user?.role);
  const canManage = hasCapability(userRole, "INSURANCE_MANAGE");
  const policiesQuery = useInsurancePolicies({
    page,
    pageSize: 25,
    search: debouncedSearch || undefined,
    status: filters.status === "all" ? undefined : (filters.status as never),
    eligibilityStatus: filters.eligibility === "all" ? undefined : (filters.eligibility as never),
  });
  const providersQuery = useInsuranceProviders({ page: 1, pageSize: 200, isActive: true });
  const patientsQuery = usePatients({ page: 1, pageSize: 200 });
  const createPolicy = useCreateInsurancePolicy();
  const verifyEligibility = useVerifyInsuranceEligibility();

  const columns: Column<InsurancePolicy>[] = [
      {
        key: "patient",
        header: t("common.patient"),
        cell: (policy) => (
          <Link href={routes.insurance.policyDetail(policy.id)} className="flex flex-col hover:underline">
            <span className="font-medium">{policy.patientName}</span>
            <span className="text-xs text-muted-foreground">{t("common.mrn")} {policy.patientMrn}</span>
          </Link>
        ),
        sortAccessor: (policy) => policy.patientName,
      },
      {
        key: "payer",
        header: t("pages.insurance.coverage"),
        cell: (policy) => (
          <div className="flex flex-col">
            <span>{policy.providerName}</span>
            <span className="text-xs text-muted-foreground">
              {policy.planName} · {policy.policyNumber}
            </span>
          </div>
        ),
      },
      {
        key: "dates",
        header: t("pages.insurance.policies.coverageDates"),
        cell: (policy) => (
          <span className="text-sm">
            {formatDate(policy.coverageStart)}
            {" → "}
            {policy.coverageEnd ? formatDate(policy.coverageEnd) : t("common.open")}
          </span>
        ),
        responsive: "md",
      },
      { key: "status", header: t("common.status"), cell: (policy) => <PolicyStatusBadge status={policy.status} /> },
      {
        key: "eligibility",
        header: t("pages.insurance.eligibility"),
        cell: (policy) => <EligibilityStatusBadge status={policy.eligibilityStatus} />,
      },
      {
        key: "actions",
        header: "",
        className: "text-right",
        cell: (policy) =>
          canManage ? (
            <Button
              variant="ghost"
              size="sm"
              disabled={verifyEligibility.isPending}
              onClick={() => void verify(policy)}
            >
              <CheckCircle2 className="h-3.5 w-3.5" /> {t("pages.insurance.policies.verify")}
            </Button>
          ) : null,
      },
  ];

  async function create(payload: InsurancePolicyPayload) {
    try {
      await createPolicy.mutateAsync(payload);
      toastSaved(t("pages.insurance.policies.toastCreated"));
      setCreating(false);
    } catch (error) {
      toastError(t("pages.insurance.policies.toastCreateFailed"), getApiErrorMessage(error));
    }
  }

  async function verify(policy: InsurancePolicy) {
    try {
      const result = await verifyEligibility.mutateAsync(policy.id);
      toastSaved(t("pages.insurance.policies.toastVerified"), `${policy.patientName}: ${t(ELIGIBILITY_STATUS_LABEL_KEY[result.status])}`);
    } catch (error) {
      toastError(t("pages.insurance.policies.toastVerifyFailed"), getApiErrorMessage(error));
    }
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.insurance.title"), href: routes.insurance.list },
          { label: t("pages.insurance.patientPolicies") },
        ]}
      />
      <PageHeader
        title={t("pages.insurance.policies.title")}
        description={t("pages.insurance.policies.description")}
        actions={
          canManage ? (
            <Button onClick={() => setCreating(true)}>
              <Plus className="h-4 w-4" /> {t("pages.insurance.policies.addPolicy")}
            </Button>
          ) : null
        }
      />

      <FilterBar
        search={filters.q}
        onSearchChange={(value) => {
          setFilters({ q: value });
          setPage(1);
        }}
        searchPlaceholder={t("pages.insurance.policies.searchPlaceholder")}
        values={{ status: filters.status, eligibility: filters.eligibility }}
        onChange={(id, value) => {
          setFilters({ [id]: value } as never);
          setPage(1);
        }}
        onReset={() => {
          resetFilters();
          setPage(1);
        }}
        filters={[
          {
            id: "status",
            label: t("common.status"),
            options: [
              { value: "active", label: t("common.active") },
              { value: "pending_verification", label: t("pages.insurance.policies.pendingVerification") },
              { value: "inactive", label: t("common.inactive") },
              { value: "expired", label: t("common.expired") },
            ],
          },
          {
            id: "eligibility",
            label: t("pages.insurance.eligibility"),
            options: [
              { value: "eligible", label: t("pages.insurance.policies.eligible") },
              { value: "ineligible", label: t("pages.insurance.policies.ineligible") },
              { value: "not_checked", label: t("pages.insurance.policies.notChecked") },
              { value: "pending", label: t("pages.insurance.status.pending") },
              { value: "error", label: t("pages.insurance.policies.error") },
            ],
          },
        ]}
      />

      <DataTable
        columns={columns}
        rows={policiesQuery.data?.data ?? []}
        rowKey={(policy) => policy.id}
        isLoading={policiesQuery.isLoading}
        error={
          policiesQuery.isError
            ? { message: getApiErrorMessage(policiesQuery.error), onRetry: () => policiesQuery.refetch() }
            : null
        }
        emptyTitle={t("pages.insurance.policies.emptyTitle")}
        emptyDescription={t("pages.insurance.policies.emptyDesc")}
        emptyAction={
          canManage ? (
            <Button size="sm" onClick={() => setCreating(true)}>
              <FilePlus2 className="h-4 w-4" /> {t("pages.insurance.policies.addFirst")}
            </Button>
          ) : null
        }
        page={policiesQuery.data?.page ?? page}
        pageSize={policiesQuery.data?.pageSize ?? 25}
        total={policiesQuery.data?.total ?? 0}
        onPageChange={setPage}
      />

      <Sheet open={creating} onOpenChange={setCreating}>
        <SheetContent>
          <SheetHeader>
            <SheetTitle>{t("pages.insurance.policies.createTitle")}</SheetTitle>
            <SheetDescription>
              {t("pages.insurance.policies.createDesc")}
            </SheetDescription>
          </SheetHeader>
          <SheetBody>
            <PolicyForm
              patients={patientsQuery.data?.data ?? []}
              providers={providersQuery.data?.data ?? []}
              loading={createPolicy.isPending}
              onCancel={() => setCreating(false)}
              onSubmit={create}
            />
          </SheetBody>
        </SheetContent>
      </Sheet>
    </>
  );
}
