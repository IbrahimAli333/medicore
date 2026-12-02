import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import { type AppointmentStatus } from "@/types/appointment";

const VARIANT: Record<
  AppointmentStatus,
  React.ComponentProps<typeof Badge>["variant"]
> = {
  scheduled: "muted",
  confirmed: "default",
  checked_in: "warning",
  in_progress: "default",
  completed: "success",
  cancelled: "destructive",
  no_show: "destructive",
};

const LABEL_KEY: Record<AppointmentStatus, TranslationKey> = {
  scheduled: "appointment.status.scheduled",
  confirmed: "appointment.status.confirmed",
  checked_in: "appointment.status.checked_in",
  in_progress: "appointment.status.in_progress",
  completed: "appointment.status.completed",
  cancelled: "appointment.status.cancelled",
  no_show: "appointment.status.no_show",
};

export function AppointmentStatusBadge({
  status,
}: {
  status: AppointmentStatus;
}) {
  const { t } = useI18n();
  return <Badge variant={VARIANT[status]}>{t(LABEL_KEY[status])}</Badge>;
}
