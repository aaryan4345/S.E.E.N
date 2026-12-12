import { RecentChats } from "@/components/chats/recent-chats";
import { UploadPanel } from "@/components/upload/upload-panel";

const MODULES = [
  {
    name: "People",
    icon: "🧑‍🤝‍🧑",
    description:
      "A personality read for each person, built from how they actually text, with the messages to prove it.",
  },
  {
    name: "Group",
    icon: "💬",
    description: "The group's collective humour, recurring patterns and evidence-backed awards.",
  },
  {
    name: "Fictional Universe",
    icon: "🎬",
    description:
      "Your group recast as an anime, sitcom, fantasy kingdom or horror film: cast, roles, powers and a full season.",
  },
  {
    name: "Chat Wrapped",
    icon: "🎁",
    description: "A recap of your conversation built from real, calculated statistics.",
  },
  {
    name: "Lore",
    icon: "📜",
    description: "The inside jokes, traditions and turning points that make the group the group.",
  },
  {
    name: "Ask",
    icon: "❓",
    description: "Questions about your chat, answered from the messages themselves.",
  },
] as const;

export default function Home() {
  return (
    <div className="mx-auto max-w-6xl px-5 sm:px-8">
      <section className="grid gap-10 pb-14 pt-12 sm:pt-20 lg:grid-cols-12 lg:gap-10 lg:pb-20">
        <div className="self-center lg:col-span-7">
          <p className="badge mb-6 bg-paper-raised text-ok">For WhatsApp group chats and DMs</p>
          <h1 className="title-card text-display">
            Your group chat, <span className="text-story">recast</span> as a universe.
          </h1>
          {/* Product description styled as a short chat thread (decoration, not chat data). */}
          <div className="mt-8 flex max-w-xl flex-col gap-2 text-[1.05rem] leading-relaxed">
            <p className="bubble bubble--in">
              Upload a chat export and meet the personalities behind the messages, grounded in what
              was actually said.
            </p>
            <p className="bubble bubble--out">
              Then see your friends as an anime cast, a sitcom ensemble or a fantasy court ✨
            </p>
          </div>
        </div>
        <div className="lg:col-span-5">
          <UploadPanel />
        </div>
      </section>

      <RecentChats />

      <section aria-labelledby="modules-heading" className="pb-20">
        <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <h2 id="modules-heading" className="title-card text-headline">
            Explore your chat
          </h2>
          <span className="badge bg-paper-raised text-sky">Six ways to explore</span>
        </div>
        <ol className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {MODULES.map((module, index) => (
            <li
              key={module.name}
              className="anime-panel pop"
            >
              <div className="flex gap-4 p-5">
                <span aria-hidden className="story-ring size-14 shrink-0">
                  <span className="grid size-full place-items-center bg-paper-sunk text-2xl">{module.icon}</span>
                </span>
                <div>
                <p className="font-mono text-xs text-signal">
                  {String(index + 1).padStart(2, "0")} / {MODULES.length}
                </p>
                <h3 className="mt-0.5 font-display text-xl">{module.name}</h3>
                <p className="mt-2 text-[0.95rem] leading-relaxed text-ink-muted">
                  {module.description}
                </p>
                </div>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
