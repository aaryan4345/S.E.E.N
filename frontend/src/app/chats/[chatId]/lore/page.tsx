import type { Metadata } from "next";
import { LorePage } from "@/components/wrapped/lore-page";

export const metadata: Metadata = { title: "Group lore · Your Chat Universe" };
export default function Page() { return <LorePage />; }
