import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import {
  type AuthorizationStatus,
  type ClaimStatus,
  type EligibilityStatus,
  type PolicyStatus,
} from "@/types/insurance";

const CLAIM_VARIANT: Record<
  ClaimStatus,
  React.ComponentProps<typeof Badge>["variant"]
> = {
  pending: "muted",
  submitted: "default",
  denied: "destructive",
  approved: "success",
  partially_approved: "warning",
};

export const CLAIM_STATUS_LABEL_KEY: Record<ClaimStatus, TranslationKey> = {
  pending: "pages.insurance.status.pending",
  submitted: "pages.insurance.status.submitted",
  denied: "pages.insurance.status.denied",
  approved: "pages.insurance.status.approved",
  partially_approved: "pages.insurance.status.partiallyApproved",
};

const POLICY_VARIANT: Record<
  PolicyStatus,
  React.ComponentProps<typeof Badge>["variant"]
> = {
  active: "success",
  inactive: "muted",
  expired: "destructive",
  pending_verification: "warning",
};

export const POLICY_STATUS_LABEL_KEY: Record<PolicyStatus, TranslationKey> = {
  active: "common.active",
  inactive: "common.inactive",
  expired: "common.expired",
  pending_verification: "pages.insurance.policies.pendingVerification",
};

const ELIGIBILITY_VARIANT: Record<
  EligibilityStatus,
  React.ComponentProps<typeof Badge>["variant"]
> = {
  not_checked: "muted",
  eligible: "success",
  ineligible: "destructive",
  pending: "warning",
  error: "destructive",
};

export const ELIGIBILITY_STATUS_LABEL_KEY: Record<EligibilityStatus, TranslationKey> = {
  not_checked: "pages.insurance.policies.notChecked",
  eligible: "pages.insurance.policies.eligible",
  ineligible: "pages.insurance.policies.ineligible",
  pending: "pages.insurance.status.pending",
  error: "pages.insurance.policies.error",
};

const AUTH_VARIANT: Record<
  AuthorizationStatus,
  React.ComponentProps<typeof Badge>["variant"]
> = {
  pending: "warning",
  approved: "success",
  denied: "destructive",
  expired: "muted",
  cancelled: "muted",
};

const AUTH_LABEL: Record<AuthorizationStatus, TranslationKey> = {
  pending: "pages.insurance.status.pending",
  approved: "pages.insurance.status.approved",
  denied: "pages.insurance.status.denied",
  expired: "common.expired",
  cancelled: "common.cancelled",
};

export function ClaimStatusBadge({ status }: { status: ClaimStatus }) {
  const { t } = useI18n();
  return <Badge variant={CLAIM_VARIANT[status]}>{t(CLAIM_STATUS_LABEL_KEY[status])}</Badge>;
}

export function PolicyStatusBadge({ status }: { status: PolicyStatus }) {
  const { t } = useI18n();
  return <Badge variant={POLICY_VARIANT[status]}>{t(POLICY_STATUS_LABEL_KEY[status])}</Badge>;
}

export function EligibilityStatusBadge({ status }: { status: EligibilityStatus }) {
  const { t } = useI18n();
  return <Badge variant={ELIGIBILITY_VARIANT[status]}>{t(ELIGIBILITY_STATUS_LABEL_KEY[status])}</Badge>;
}

export function AuthorizationStatusBadge({ status }: { status: AuthorizationStatus }) {
  const { t } = useI18n();
  return <Badge variant={AUTH_VARIANT[status]}>{t(AUTH_LABEL[status])}</Badge>;
}
