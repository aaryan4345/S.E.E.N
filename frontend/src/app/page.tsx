const MODULES = [
  {
    name: "People",
    description:
      "A personality read for each person, built from how they actually text, with the messages to prove it.",
  },
  {
    name: "Group",
    description: "The group's collective humour, recurring patterns and evidence-backed awards.",
  },
  {
    name: "Fictional Universe",
    description:
      "Your group recast as an anime, sitcom, fantasy kingdom or horror film: cast, roles, powers and a full season.",
  },
  {
    name: "Chat Wrapped",
    description: "A recap of your conversation built from real, calculated statistics.",
  },
  {
    name: "Lore",
    description: "The inside jokes, traditions and turning points that make the group the group.",
  },
  {
    name: "Ask",
    description: "Questions about your chat, answered from the messages themselves.",
  },
] as const;

export default function Home() {
  return (
    <div className="mx-auto max-w-6xl px-5 sm:px-8">
      <section className="grid gap-10 pb-16 pt-14 sm:pt-20 lg:grid-cols-12 lg:gap-8 lg:pb-24">
        <div className="lg:col-span-8">
          <p className="mb-6 font-mono text-xs uppercase tracking-[0.16em] text-ink-muted">
            For WhatsApp group chats and DMs
          </p>
          <h1 className="font-display text-display font-medium">
            Your group chat, <em className="font-normal italic text-signal">recast</em> as a
            universe.
          </h1>
          <p className="mt-8 max-w-xl text-lg leading-relaxed text-ink-muted">
            Upload a chat export and meet the personalities behind the messages, grounded in what
            was actually said. Then see your friends as an anime cast, a sitcom ensemble or a
            fantasy court.
          </p>
        </div>
        <aside className="self-end border-l-2 border-signal pl-5 lg:col-span-4">
          <p className="text-sm font-medium">Uploads are not open yet.</p>
          <p className="mt-1 text-sm leading-relaxed text-ink-muted">
            The chat importer is the next part being built. Nothing on this page analyses data
            yet.
          </p>
        </aside>
      </section>

      <section aria-labelledby="modules-heading" className="border-t border-ink pb-20 pt-8">
        <div className="mb-8 flex items-baseline justify-between gap-4">
          <h2 id="modules-heading" className="font-display text-headline font-medium">
            What it will do
          </h2>
          <span className="font-mono text-xs uppercase tracking-[0.14em] text-ink-muted">
            In development
          </span>
        </div>
        <ol className="grid gap-x-10 sm:grid-cols-2 lg:grid-cols-3">
          {MODULES.map((module, index) => (
            <li key={module.name} className="border-t border-line py-6">
              <div className="flex items-baseline gap-3">
                <span className="font-mono text-xs text-ink-faint">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <h3 className="font-display text-xl font-medium">{module.name}</h3>
              </div>
              <p className="mt-2 pl-8 text-[0.95rem] leading-relaxed text-ink-muted">
                {module.description}
              </p>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
