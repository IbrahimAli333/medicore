"use client";

import { ArrowLeft, CheckCircle2, Plus } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";

import { AuthorizationForm } from "@/components/insurance/authorization-form";
import {
  AuthorizationStatusBadge,
  ELIGIBILITY_STATUS_LABEL_KEY,
  EligibilityStatusBadge,
  PolicyStatusBadge,
} from "@/components/insurance/claim-status-badge";
import { PolicyForm } from "@/components/insurance/policy-form";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { DataTable, type Column } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Sheet,
  SheetBody,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useAppointments } from "@/lib/hooks/use-appointments";
import {
  useCreateInsuranceAuthorization,
  useInsuranceAuthorizations,
  useInsurancePolicy,
  useInsuranceProviders,
  useUpdateInsurancePolicy,
  useVerifyInsuranceEligibility,
} from "@/lib/hooks/use-insurance";
import { usePatients } from "@/lib/hooks/use-patients";
import { useVisits } from "@/lib/hooks/use-visits";
import { formatDate, formatDateTime } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import {
  type InsuranceAuthorization,
  type InsuranceAuthorizationPayload,
  type InsurancePolicyPayload,
} from "@/types/insurance";

export default function InsurancePolicyDetailPage() {
  const { t } = useI18n();
  const params = useParams<{ id: string }>();
  const userRole = useAuthStore((s) => s.user?.role);
  const canManage = hasCapability(userRole, "INSURANCE_MANAGE");
  const canViewAppointments = hasCapability(userRole, "APPOINTMENTS_VIEW");
  const canViewVisits = hasCapability(userRole, "VISITS_VIEW");
  const [editingPolicy, setEditingPolicy] = useState(false);
  const [creatingAuth, setCreatingAuth] = useState(false);
  const policyQuery = useInsurancePolicy(params.id);
  const authorizationsQuery = useInsuranceAuthorizations({
    page: 1,
    pageSize: 50,
    policyId: params.id,
  });
  const providersQuery = useInsuranceProviders({ page: 1, pageSize: 200, isActive: true });
  const patientsQuery = usePatients({ page: 1, pageSize: 200 });
  const policy = policyQuery.data;
  const appointmentsQuery = useAppointments(
    { page: 1, pageSize: 100, patientId: policy?.patientId },
    { enabled: creatingAuth && canViewAppointments && Boolean(policy?.patientId) },
  );
  const visitsQuery = useVisits(
    { page: 1, pageSize: 100, patientId: policy?.patientId },
    { enabled: creatingAuth && canViewVisits && Boolean(policy?.patientId) },
  );
  const verifyEligibility = useVerifyInsuranceEligibility();
  const updatePolicy = useUpdateInsurancePolicy();
  const createAuthorization = useCreateInsuranceAuthorization();

  const authColumns = useMemo<Column<InsuranceAuthorization>[]>(
    () => [
      {
        key: "service",
        header: t("pages.insurance.policies.service"),
        cell: (authorization) => (
          <div className="flex flex-col">
            <span className="font-medium">{authorization.serviceType}</span>
            <span className="text-xs text-muted-foreground">
              {authorization.authorizationNumber ?? t("pages.insurance.policies.noAuthNumber")}
            </span>
          </div>
        ),
      },
      {
        key: "status",
        header: t("common.status"),
        cell: (authorization) => <AuthorizationStatusBadge status={authorization.status} />,
      },
      {
        key: "expires",
        header: t("pages.insurance.policies.expires"),
        cell: (authorization) => formatDate(authorization.expiresAt),
      },
      {
        key: "linked",
        header: t("pages.insurance.policies.linkedWorkflow"),
        cell: (authorization) =>
          authorization.visitId
            ? authorization.visitReference ?? t("pages.insurance.policies.visitReferenceUnavailable")
            : authorization.appointmentId
              ? t("pages.insurance.policies.appointmentRef", { id: authorization.appointmentId })
              : "—",
        responsive: "lg",
      },
    ],
    [t],
  );

  async function verify() {
    if (!policy) return;
    try {
      const result = await verifyEligibility.mutateAsync(policy.id);
      toastSaved(t("pages.insurance.policies.toastVerified"), `${policy.patientName}: ${t(ELIGIBILITY_STATUS_LABEL_KEY[result.status])}`);
      await policyQuery.refetch();
    } catch (error) {
      toastError(t("pages.insurance.policies.toastVerifyFailed"), getApiErrorMessage(error));
    }
  }

  async function update(payload: InsurancePolicyPayload) {
    if (!policy) return;
    try {
      await updatePolicy.mutateAsync({ id: policy.id, payload });
      toastSaved(t("pages.insurance.policies.toastUpdated"));
      setEditingPolicy(false);
    } catch (error) {
      toastError(t("pages.insurance.policies.toastUpdateFailed"), getApiErrorMessage(error));
    }
  }

  async function createAuth(payload: InsuranceAuthorizationPayload) {
    try {
      await createAuthorization.mutateAsync(payload);
      toastSaved(t("pages.insurance.policies.toastAuthSaved"));
      setCreatingAuth(false);
      await authorizationsQuery.refetch();
    } catch (error) {
      toastError(t("pages.insurance.policies.toastAuthSaveFailed"), getApiErrorMessage(error));
    }
  }

  if (policyQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24" />
        <Skeleton className="h-80" />
      </div>
    );
  }

  if (policyQuery.isError || !policy) {
    return (
      <ErrorState
        description={getApiErrorMessage(policyQuery.error)}
        onRetry={() => policyQuery.refetch()}
      />
    );
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.insurance.title"), href: routes.insurance.list },
          { label: t("pages.insurance.patientPolicies"), href: routes.insurance.policies },
          { label: policy.policyNumber },
        ]}
      />
      <PageHeader
        title={`${policy.patientName} · ${policy.providerName}`}
        description={`${t("common.mrn")} ${policy.patientMrn} · ${policy.planName}`}
        actions={
          <>
            <PolicyStatusBadge status={policy.status} />
            <EligibilityStatusBadge status={policy.eligibilityStatus} />
            <Button variant="outline" asChild>
              <Link href={routes.insurance.policies}>
                <ArrowLeft className="h-4 w-4" /> {t("common.back")}
              </Link>
            </Button>
            {canManage ? (
              <>
                <Button variant="outline" onClick={() => void verify()}>
                  <CheckCircle2 className="h-4 w-4" /> {t("pages.insurance.policies.verifyEligibility")}
                </Button>
                <Button onClick={() => setEditingPolicy(true)}>{t("pages.insurance.policies.editPolicy")}</Button>
              </>
            ) : null}
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>{t("pages.insurance.coverage")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <Row label={t("insurance.provider")} value={policy.providerName} />
            <Row label={t("pages.insurance.payerId")} value={policy.payerId ?? "—"} />
            <Row label={t("pages.insurance.policyNumber")} value={policy.policyNumber} />
            <Row label={t("pages.insurance.policies.groupNumber")} value={policy.groupNumber ?? "—"} />
            <Row label={t("common.priority")} value={policy.isPrimary ? t("pages.insurance.policies.primary") : t("pages.insurance.policies.secondary")} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>{t("pages.insurance.eligibility")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <Row label={t("pages.insurance.policies.coverageStart")} value={formatDate(policy.coverageStart)} />
            <Row label={t("pages.insurance.policies.coverageEnd")} value={policy.coverageEnd ? formatDate(policy.coverageEnd) : t("common.open")} />
            <Row label={t("pages.insurance.policies.lastChecked")} value={formatDateTime(policy.eligibilityCheckedAt)} />
            <Row label={t("pages.insurance.policies.reference")} value={policy.eligibilityReference ?? "—"} />
            <Row label={t("pages.insurance.claims.notes")} value={policy.eligibilityNotes ?? "—"} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>{t("pages.insurance.policies.subscriber")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <Row label={t("pages.insurance.policies.subscriber")} value={policy.subscriberName ?? policy.patientName} />
            <Row label={t("pages.insurance.policies.relationship")} value={policy.subscriberRelationship ?? t("pages.insurance.policies.selfUnknown")} />
            <Row label={t("common.patient")} value={`${policy.patientName} · ${t("common.mrn")} ${policy.patientMrn}`} />
            <Row label={t("common.created")} value={formatDateTime(policy.createdAt)} />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle>{t("pages.insurance.policies.authTracking")}</CardTitle>
            <p className="mt-1 text-sm text-muted-foreground">
              {t("pages.insurance.policies.authTrackingDesc")}
            </p>
          </div>
          {canManage ? (
            <Button size="sm" onClick={() => setCreatingAuth(true)}>
              <Plus className="h-4 w-4" /> {t("pages.insurance.policies.newPreAuth")}
            </Button>
          ) : null}
        </CardHeader>
        <CardContent>
          <DataTable
            columns={authColumns}
            rows={authorizationsQuery.data?.data ?? []}
            rowKey={(authorization) => authorization.id}
            isLoading={authorizationsQuery.isLoading}
            error={
              authorizationsQuery.isError
                ? { message: getApiErrorMessage(authorizationsQuery.error), onRetry: () => authorizationsQuery.refetch() }
                : null
            }
            emptyTitle={t("pages.insurance.policies.noPreAuths")}
            emptyDescription={t("pages.insurance.policies.noPreAuthsDesc")}
          />
        </CardContent>
      </Card>

      <Sheet open={editingPolicy} onOpenChange={setEditingPolicy}>
        <SheetContent>
          <SheetHeader>
            <SheetTitle>{t("pages.insurance.policies.editTitle")}</SheetTitle>
            <SheetDescription>{t("pages.insurance.policies.editDesc")}</SheetDescription>
          </SheetHeader>
          <SheetBody>
            <PolicyForm
              policy={policy}
              patients={patientsQuery.data?.data ?? []}
              providers={providersQuery.data?.data ?? []}
              loading={updatePolicy.isPending}
              onCancel={() => setEditingPolicy(false)}
              onSubmit={update}
            />
          </SheetBody>
        </SheetContent>
      </Sheet>

      <Sheet open={creatingAuth} onOpenChange={setCreatingAuth}>
        <SheetContent>
          <SheetHeader>
            <SheetTitle>{t("pages.insurance.policies.newAuthTitle")}</SheetTitle>
            <SheetDescription>{t("pages.insurance.policies.newAuthDesc")}</SheetDescription>
          </SheetHeader>
          <SheetBody>
            <AuthorizationForm
              policy={policy}
              appointments={canViewAppointments ? appointmentsQuery.data?.data ?? [] : []}
              visits={canViewVisits ? visitsQuery.data?.data ?? [] : []}
              loading={createAuthorization.isPending}
              onCancel={() => setCreatingAuth(false)}
              onSubmit={createAuth}
            />
          </SheetBody>
        </SheetContent>
      </Sheet>
    </>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4">
      <span className="text-muted-foreground">{label}</span>
      <span className="max-w-[65%] text-right font-medium">{value}</span>
    </div>
  );
}
