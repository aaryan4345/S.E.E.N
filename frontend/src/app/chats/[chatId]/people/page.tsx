import type { Metadata } from "next";
import { PeopleList } from "@/components/people/people-list";

export const metadata: Metadata = { title: "People · Your Chat Universe" };

export default function PeoplePage() {
  return <PeopleList />;
}
