import type { Metadata } from "next";
import { Suspense } from "react";
import { ProfileView } from "@/components/people/profile-view";

export const metadata: Metadata = { title: "Profile · Your Chat Universe" };

export default function ProfilePage({
  params,
}: PageProps<"/chats/[chatId]/people/[participantId]">) {
  return (
    <Suspense
      fallback={<p className="py-16 text-center text-ink-muted">Loading…</p>}
    >
      {params.then(({ participantId }) => (
        <ProfileView participantId={participantId} />
      ))}
    </Suspense>
  );
}
