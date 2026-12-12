import type { Metadata } from "next";
import { UniverseStudio } from "@/components/universe/universe-studio";

export const metadata: Metadata = { title: "Fictional universe · Your Chat Universe" };
export default function UniversePage() { return <UniverseStudio />; }
