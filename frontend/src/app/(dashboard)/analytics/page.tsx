import { type Metadata } from "next";

import { AnalyticsCommandCenter } from "@/components/analytics/analytics-command-center";

export const metadata: Metadata = { title: "Analytics" };

export default function AnalyticsPage() {
  return <AnalyticsCommandCenter />;
}
