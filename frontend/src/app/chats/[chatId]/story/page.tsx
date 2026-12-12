import type { Metadata } from "next";
import { GroupStory } from "@/components/story/group-story";

export const metadata: Metadata = { title: "Group story · S.E.E.N." };

export default function StoryPage() {
  return <GroupStory />;
}
