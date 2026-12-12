import type { Metadata } from "next";
import { GroupDashboard } from "@/components/group/group-dashboard";

export const metadata: Metadata = { title: "Group · Your Chat Universe" };
export default function GroupPage() { return <GroupDashboard />; }
