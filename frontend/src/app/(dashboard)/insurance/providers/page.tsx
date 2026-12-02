"use client";

import { Edit3, Plus, ShieldCheck, Trash2 } from "lucide-react";
import { useState } from "react";

import { ProviderForm } from "@/components/insurance/provider-form";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable, type Column } from "@/components/shared/data-table";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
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
  useCreateInsuranceProvider,
  useDeactivateInsuranceProvider,
  useInsuranceProviders,
  useUpdateInsuranceProvider,
} from "@/lib/hooks/use-insurance";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type InsuranceProvider, type InsuranceProviderPayload } from "@/types/insurance";

export default function InsuranceProvidersPage() {
  const { t } = useI18n();
  const [filters, setFilters, resetFilters] = useUrlState({ q: "", status: "all" });
  const debouncedSearch = useDebounce(filters.q, 250);
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<InsuranceProvider | null>(null);
  const [deactivateTarget, setDeactivateTarget] =
    useState<InsuranceProvider | null>(null);
  const userRole = useAuthStore((s) => s.user?.role);
  const canManage = hasCapability(userRole, "INSURANCE_MANAGE");
  const providersQuery = useInsuranceProviders({
    page,
    pageSize: 25,
    search: debouncedSearch || undefined,
    isActive: filters.status === "all" ? undefined : filters.status === "active",
  });
  const createProvider = useCreateInsuranceProvider();
  const updateProvider = useUpdateInsuranceProvider();
  const deactivateProvider = useDeactivateInsuranceProvider();

  const columns: Column<InsuranceProvider>[] = [
      {
        key: "provider",
        header: t("insurance.provider"),
        cell: (provider) => (
          <div className="flex flex-col">
            <span className="font-medium">{provider.name}</span>
            <span className="text-xs text-muted-foreground">{provider.payerId ?? t("pages.insurance.noPayerId")}</span>
          </div>
        ),
        sortAccessor: (provider) => provider.name,
      },
      {
        key: "edi",
        header: t("pages.insurance.providers.ediEndpoint"),
        cell: (provider) => provider.ediEndpoint ?? "—",
        responsive: "md",
      },
      {
        key: "contact",
        header: t("pages.insurance.contact"),
        cell: (provider) => (
          <div className="flex flex-col text-sm">
            <span>{provider.contactEmail ?? "—"}</span>
            <span className="text-xs text-muted-foreground">{provider.contactPhone ?? t("pages.insurance.providers.noPhone")}</span>
          </div>
        ),
      },
      {
        key: "status",
        header: t("common.status"),
        cell: (provider) => (
          <Badge variant={provider.isActive ? "success" : "muted"}>
            {provider.isActive ? t("common.active") : t("common.inactive")}
          </Badge>
        ),
      },
      {
        key: "actions",
        header: "",
        className: "text-right",
        cell: (provider) =>
          canManage ? (
            <div className="flex justify-end gap-2">
              <Button variant="ghost" size="sm" onClick={() => setEditing(provider)}>
                <Edit3 className="h-3.5 w-3.5" /> {t("common.edit")}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="text-destructive hover:text-destructive"
                disabled={!provider.isActive || deactivateProvider.isPending}
                onClick={() => setDeactivateTarget(provider)}
              >
                <Trash2 className="h-3.5 w-3.5" /> {t("pages.insurance.providers.deactivate")}
              </Button>
            </div>
          ) : null,
      },
    ];

  async function create(payload: InsuranceProviderPayload) {
    try {
      await createProvider.mutateAsync(payload);
      toastSaved(t("pages.insurance.providers.toastCreated"));
      setCreating(false);
    } catch (error) {
      toastError(t("pages.insurance.providers.toastCreateFailed"), getApiErrorMessage(error));
    }
  }

  async function update(payload: InsuranceProviderPayload) {
    if (!editing) return;
    try {
      await updateProvider.mutateAsync({ id: editing.id, payload });
      toastSaved(t("pages.insurance.providers.toastUpdated"));
      setEditing(null);
    } catch (error) {
      toastError(t("pages.insurance.providers.toastUpdateFailed"), getApiErrorMessage(error));
    }
  }

  async function confirmDeactivate() {
    if (!deactivateTarget) return;
    try {
      await deactivateProvider.mutateAsync(deactivateTarget.id);
      toastSaved(t("pages.insurance.providers.toastDeactivated", { name: deactivateTarget.name }));
      setDeactivateTarget(null);
    } catch (error) {
      toastError(t("pages.insurance.providers.toastDeactivateFailed"), getApiErrorMessage(error));
    }
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.insurance.title"), href: routes.insurance.list },
          { label: t("insurance.providers") },
        ]}
      />
      <PageHeader
        title={t("pages.insurance.providers.title")}
        description={t("pages.insurance.providers.description")}
        actions={
          canManage ? (
            <Button onClick={() => setCreating(true)}>
              <Plus className="h-4 w-4" /> {t("pages.insurance.providers.addProvider")}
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
        searchPlaceholder={t("pages.insurance.providers.searchPlaceholder")}
        values={{ status: filters.status }}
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
              { value: "inactive", label: t("common.inactive") },
            ],
          },
        ]}
      />

      <DataTable
        columns={columns}
        rows={providersQuery.data?.data ?? []}
        rowKey={(provider) => provider.id}
        isLoading={providersQuery.isLoading}
        error={
          providersQuery.isError
            ? { message: getApiErrorMessage(providersQuery.error), onRetry: () => providersQuery.refetch() }
            : null
        }
        emptyTitle={t("pages.insurance.noProviders")}
        emptyDescription={t("pages.insurance.providers.emptyDesc")}
        emptyAction={
          canManage ? (
            <Button size="sm" onClick={() => setCreating(true)}>
              <ShieldCheck className="h-4 w-4" /> {t("pages.insurance.providers.addFirst")}
            </Button>
          ) : null
        }
        page={providersQuery.data?.page ?? page}
        pageSize={providersQuery.data?.pageSize ?? 25}
        total={providersQuery.data?.total ?? 0}
        onPageChange={setPage}
      />

      <Sheet open={creating || Boolean(editing)} onOpenChange={(open) => {
        if (!open) {
          setCreating(false);
          setEditing(null);
        }
      }}>
        <SheetContent>
          <SheetHeader>
            <SheetTitle>{editing ? t("pages.insurance.providers.editTitle") : t("pages.insurance.providers.addTitle")}</SheetTitle>
            <SheetDescription>
              {t("pages.insurance.providers.sheetDesc")}
            </SheetDescription>
          </SheetHeader>
          <SheetBody>
            <ProviderForm
              provider={editing}
              loading={createProvider.isPending || updateProvider.isPending}
              onCancel={() => {
                setCreating(false);
                setEditing(null);
              }}
              onSubmit={editing ? update : create}
            />
          </SheetBody>
        </SheetContent>
      </Sheet>

      <ConfirmDialog
        open={Boolean(deactivateTarget)}
        onOpenChange={(open) => !open && setDeactivateTarget(null)}
        title={t("pages.insurance.providers.deactivateConfirmTitle", {
          name: deactivateTarget?.name ?? t("pages.insurance.providers.providerFallback"),
        })}
        description={t("pages.insurance.providers.deactivateConfirmDesc")}
        confirmLabel={t("pages.insurance.providers.deactivate")}
        destructive
        loading={deactivateProvider.isPending}
        onConfirm={confirmDeactivate}
      />
    </>
  );
}
