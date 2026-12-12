/**
 * Site-wide scenery for the social-feed theme: a near-black background with soft colour glows,
 * a faint doodle pattern of chat icons (speech bubbles, hearts, hashtags, at-signs, ticks) and a
 * few reaction emojis floating upwards. Original artwork, no platform's logo or exact branding.
 * Purely decorative: fixed behind the page, hidden from assistive tech and from print; the
 * floating reactions stop under reduced-motion settings.
 */

const REACTIONS = [
  { emoji: "❤️", left: 6, duration: 26, delay: -4, size: 1.6 },
  { emoji: "😂", left: 18, duration: 32, delay: -19, size: 1.3 },
  { emoji: "🔥", left: 84, duration: 28, delay: -9, size: 1.5 },
  { emoji: "👀", left: 93, duration: 36, delay: -25, size: 1.2 },
  { emoji: "💬", left: 72, duration: 30, delay: -15, size: 1.3 },
  { emoji: "✨", left: 30, duration: 40, delay: -33, size: 1.1 },
] as const;

// One tile of the doodle wallpaper, drawn as line icons.
const DOODLE = `<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220' viewBox='0 0 220 220' fill='none' stroke='#c4b5fd' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>
<path d='M20 30h44a8 8 0 0 1 8 8v20a8 8 0 0 1-8 8H38l-12 10v-10h-6a8 8 0 0 1-8-8V38a8 8 0 0 1 8-8z'/>
<path d='M150 40c-6-8-20-4-18 7 2 8 18 18 18 18s16-10 18-18c2-11-12-15-18-7z'/>
<path d='M40 140l-6 34M58 140l-6 34M28 151h34M26 163h34'/>
<circle cx='160' cy='160' r='10'/><path d='M170 160v5a7 7 0 0 0 14 0v-5a24 24 0 1 0-9 19'/>
<path d='M110 100l7 7 13-14M100 100l7 7'/>
<path d='M188 100l4 8 9 1-7 6 2 9-8-5-8 5 2-9-7-6 9-1z'/>
</svg>`;

export function SocialBackdrop() {
  return (
    <div aria-hidden className="social-backdrop pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <div className="absolute -left-40 -top-40 size-[34rem] rounded-full bg-[#db2777] opacity-[0.16] blur-3xl" />
      <div className="absolute -right-32 top-24 size-[30rem] rounded-full bg-[#7c3aed] opacity-[0.2] blur-3xl" />
      <div className="absolute -bottom-48 left-1/3 size-[36rem] rounded-full bg-[#f59e0b] opacity-[0.09] blur-3xl" />
      <div className="absolute bottom-10 -left-24 size-[22rem] rounded-full bg-[#10b981] opacity-[0.1] blur-3xl" />
      <div
        className="absolute inset-0 opacity-[0.05]"
        style={{ backgroundImage: `url("data:image/svg+xml,${encodeURIComponent(DOODLE)}")` }}
      />
      {REACTIONS.map((r) => (
        <span
          key={r.emoji}
          className="reaction"
          style={{
            left: `${r.left}%`,
            fontSize: `${r.size}rem`,
            animationDuration: `${r.duration}s`,
            animationDelay: `${r.delay}s`,
          }}
        >
          {r.emoji}
        </span>
      ))}
    </div>
  );
}
