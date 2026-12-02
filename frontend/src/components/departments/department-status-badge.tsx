import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import { type DepartmentStatus } from "@/types/department";

const VARIANT: Record<
  DepartmentStatus,
  React.ComponentProps<typeof Badge>["variant"]
> = {
  active: "success",
  paused: "warning",
  archived: "muted",
};

const LABEL: Record<DepartmentStatus, TranslationKey> = {
  active: "common.active",
  paused: "common.paused",
  archived: "common.archived",
};

export function DepartmentStatusBadge({ status }: { status: DepartmentStatus }) {
  const { t } = useI18n();
  return <Badge variant={VARIANT[status]}>{t(LABEL[status])}</Badge>;
}
