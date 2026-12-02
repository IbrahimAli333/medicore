import { type Visit, type VisitStatus } from "@/types/visit";

const WAITING_STATUSES = new Set<VisitStatus>(["checked_in", "triaged"]);

type WaitVisit = Pick<Visit, "status" | "arrivedAt">;

export function visitWaitMinutes(
  visit: WaitVisit,
  now: number = Date.now(),
): number | null {
  if (!WAITING_STATUSES.has(visit.status) || !visit.arrivedAt) return null;
  const arrived = new Date(visit.arrivedAt).getTime();
  if (!Number.isFinite(arrived)) return null;
  return Math.max(0, Math.round((now - arrived) / 60_000));
}

export function formatWaitMinutes(
  minutes: number,
  units: { minute: string; hour: string; day: string },
): string {
  const safeMinutes = Math.max(0, Math.round(minutes));
  if (safeMinutes < 60) return `${safeMinutes} ${units.minute}`;

  const hours = Math.floor(safeMinutes / 60);
  const remainderMinutes = safeMinutes % 60;
  if (hours < 24) {
    return remainderMinutes
      ? `${hours}${units.hour} ${remainderMinutes}${units.minute}`
      : `${hours}${units.hour}`;
  }

  const days = Math.floor(hours / 24);
  const remainderHours = hours % 24;
  return remainderHours ? `${days}${units.day} ${remainderHours}${units.hour}` : `${days}${units.day}`;
}
