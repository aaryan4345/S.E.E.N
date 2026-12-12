import type { Metadata } from "next";
import { WrappedPage } from "@/components/wrapped/wrapped-page";

export const metadata: Metadata = { title: "Chat Wrapped · Your Chat Universe" };
export default function Page() { return <WrappedPage />; }
