"use client";

import {
  Because,
  Label,
  type ObservationIndex,
} from "@/components/people/because";
import type {
  Claim,
  EvidenceMessage,
  ParticipantStats,
  PersonalityProfile,
} from "@/lib/api";
import { formatNumber } from "@/lib/format";

type Ctx = {
  observations: ObservationIndex;
  evidence: Record<string, EvidenceMessage>;
};

export function ProfileHeader({
  name,
  profile,
}: {
  name: string;
  profile: PersonalityProfile;
}) {
  return (
    <header className="max-w-3xl">
      <div className="flex flex-wrap items-center gap-2">
        <p className="font-mono text-xs uppercase tracking-[0.16em] text-ink-muted">
          {name}
        </p>
        <Label>AI interpretation</Label>
      </div>
      <h2 className="mt-3 font-display text-headline font-medium">
        {profile.archetype}
      </h2>
      <p className="mt-1 text-lg text-ink-muted">{profile.title}</p>
      <blockquote className="mt-6 border-l-2 border-signal pl-4 font-display text-2xl leading-snug">
        {profile.signature_sentence}
      </blockquote>
    </header>
  );
}

function replyTime(minutes: number | null): string | null {
  if (minutes === null) return null;
  if (minutes < 1) return "under 1 min";
  if (minutes < 60) return `${Math.round(minutes)} min`;
  return `${Math.round((minutes / 60) * 10) / 10} h`;
}

export function MeasuredStrip({ stats }: { stats: ParticipantStats }) {
  const items: [string, string][] = [
    ["Messages", formatNumber(stats.messages)],
    ["Share of the chat", `${Math.round(stats.share * 100)}%`],
    ["Words per message", formatNumber(stats.avg_words)],
    ["Questions asked", formatNumber(stats.questions)],
    ["Conversations started", formatNumber(stats.conversations_started)],
  ];
  const reply = replyTime(stats.median_reply_minutes);
  if (reply) items.push(["Typical reply time", reply]);
  return (
    <section aria-labelledby="measured-heading">
      <div className="flex items-center gap-3">
        <h3 id="measured-heading" className="text-sm font-medium">
          In numbers
        </h3>
        <Label>Measured</Label>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3 lg:grid-cols-6">
        {items.map(([label, value]) => (
          <div key={label} className="border-t border-line pt-2">
            <dt className="text-xs text-ink-muted">{label}</dt>
            <dd className="mt-0.5 font-display text-2xl tabular-nums">
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function ProfileBody({
  profile,
  ...ctx
}: { profile: PersonalityProfile } & Ctx) {
  return (
    <div className="space-y-14">
      <section className="max-w-3xl space-y-4">
        {profile.narrative.map((paragraph, i) => (
          <p key={i} className="text-lg leading-relaxed">
            {paragraph}
          </p>
        ))}
        <Because ids={profile.narrative_observation_ids} {...ctx} />
      </section>

      <section aria-labelledby="traits-heading">
        <h3 id="traits-heading" className="font-display text-2xl font-medium">
          Signature traits
        </h3>
        <ul className="mt-4 grid gap-x-10 gap-y-6 md:grid-cols-2">
          {profile.signature_traits.map((trait) => (
            <li key={trait.name} className="border-t border-ink pt-3">
              <p className="font-medium">{trait.name}</p>
              <p className="mt-1 text-sm leading-relaxed text-ink-muted">
                {trait.explanation}
              </p>
              <Because ids={trait.observation_ids} {...ctx} />
            </li>
          ))}
        </ul>
      </section>

      <div className="grid gap-x-12 gap-y-12 lg:grid-cols-2">
        <Single
          title="Communication fingerprint"
          claim={profile.communication_fingerprint}
          {...ctx}
        />
        <Single title="Humour" claim={profile.humour_profile} {...ctx} />
        <Single title="Role in the group" claim={profile.group_role} {...ctx} />
        {profile.changes_over_time ? (
          <Single
            title="How they changed over time"
            claim={profile.changes_over_time}
            {...ctx}
          />
        ) : null}
        <List
          title="Conversation habits"
          claims={profile.conversation_habits}
          {...ctx}
        />
        <List
          title="Distinctive behaviours"
          claims={profile.distinctive_behaviours}
          {...ctx}
        />
        <List title="Contradictions" claims={profile.contradictions} {...ctx} />
        <List
          title="Depending on the topic"
          claims={profile.topic_behaviour}
          {...ctx}
        />
        <List
          title="Strengths in the chat"
          claims={profile.strengths}
          {...ctx}
        />
        <List
          title="Possible blind spots"
          claims={profile.blind_spots}
          {...ctx}
        />
      </div>
    </div>
  );
}

function Single({
  title,
  claim,
  ...ctx
}: { title: string; claim: Claim } & Ctx) {
  return (
    <section>
      <h3 className="font-display text-xl font-medium">{title}</h3>
      <p className="mt-2 leading-relaxed text-ink-muted">{claim.text}</p>
      <Because ids={claim.observation_ids} {...ctx} />
    </section>
  );
}

function List({
  title,
  claims,
  ...ctx
}: { title: string; claims: Claim[] } & Ctx) {
  if (claims.length === 0) return null;
  return (
    <section>
      <h3 className="font-display text-xl font-medium">{title}</h3>
      <ul className="mt-2 space-y-4">
        {claims.map((claim, i) => (
          <li key={i}>
            <p className="leading-relaxed text-ink-muted">{claim.text}</p>
            <Because ids={claim.observation_ids} {...ctx} />
          </li>
        ))}
      </ul>
    </section>
  );
}
