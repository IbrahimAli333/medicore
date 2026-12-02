import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import { type StaffStatus } from "@/types/staff";

const VARIANT: Record<
  StaffStatus,
  React.ComponentProps<typeof Badge>["variant"]
> = {
  active: "success",
  on_leave: "warning",
  suspended: "destructive",
  terminated: "muted",
};

const LABEL: Record<StaffStatus, TranslationKey> = {
  active: "common.active",
  on_leave: "common.onLeave",
  suspended: "common.suspended",
  terminated: "common.terminated",
};

export function StaffStatusBadge({ status }: { status: StaffStatus }) {
  const { t } = useI18n();
  return <Badge variant={VARIANT[status]}>{t(LABEL[status])}</Badge>;
}
