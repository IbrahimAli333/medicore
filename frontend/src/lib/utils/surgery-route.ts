import { routes } from "@/config/routes";

export function surgeryInitialTab(pathname: string): "board" | "calendar" {
  return pathname === routes.surgery.calendar ? "calendar" : "board";
}
