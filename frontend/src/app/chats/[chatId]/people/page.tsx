import type { Metadata } from "next";
import { PeopleList } from "@/components/people/people-list";

export const metadata: Metadata = { title: "People · S.E.E.N." };

export default function PeoplePage() {
  return <PeopleList />;
}
