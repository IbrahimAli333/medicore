import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";

export type PatientStatus = "active" | "inactive" | "deceased" | "merged";

const VARIANT: Record<
  PatientStatus,
  React.ComponentProps<typeof Badge>["variant"]
> = {
  active: "success",
  inactive: "muted",
  deceased: "destructive",
  merged: "warning",
};

const LABEL_KEY: Record<PatientStatus, TranslationKey> = {
  active: "common.active",
  inactive: "common.inactive",
  deceased: "common.deceased",
  merged: "common.merged",
};

export function PatientStatusBadge({ status }: { status: PatientStatus }) {
  const { t } = useI18n();
  return <Badge variant={VARIANT[status]}>{t(LABEL_KEY[status])}</Badge>;
}
