import type { Metadata } from "next";
import { StatsView } from "@/components/stats/stats-view";

export const metadata: Metadata = { title: "Statistics · Your Chat Universe" };

export default function StatsPage() {
  return <StatsView />;
}
