import type { Metadata } from "next";
import { UniverseStudio } from "@/components/universe/universe-studio";

export const metadata: Metadata = { title: "Fictional universe · S.E.E.N." };
export default function UniversePage() { return <UniverseStudio />; }
