/**
 * The site-wide scenery: a night sky with a full moon, distant mountains, a torii gate on a hill,
 * cherry branches and drifting petals. Original vector art (no characters or scenes from existing
 * shows). Purely decorative: fixed behind the page, hidden from assistive tech and from print.
 */

// Fixed positions so the server and browser render the same petals.
const PETALS = [
  { left: 6, delay: 0, duration: 14, scale: 1 },
  { left: 14, delay: 6, duration: 17, scale: 0.8 },
  { left: 23, delay: 2.5, duration: 15, scale: 1.2 },
  { left: 31, delay: 9, duration: 19, scale: 0.7 },
  { left: 42, delay: 4, duration: 16, scale: 1 },
  { left: 51, delay: 11, duration: 18, scale: 0.9 },
  { left: 60, delay: 1, duration: 13, scale: 1.1 },
  { left: 68, delay: 7.5, duration: 17, scale: 0.75 },
  { left: 77, delay: 3, duration: 15, scale: 1 },
  { left: 85, delay: 10, duration: 20, scale: 0.85 },
  { left: 93, delay: 5, duration: 14, scale: 1.15 },
  { left: 98, delay: 12.5, duration: 18, scale: 0.8 },
] as const;

const STARS = [
  [6, 9, 1.4], [12, 22, 1], [19, 6, 1.2], [27, 15, 0.9], [33, 4, 1.5], [41, 19, 1],
  [47, 8, 1.1], [55, 24, 0.8], [62, 5, 1.3], [70, 16, 1], [76, 27, 0.9], [83, 7, 1.4],
  [89, 18, 1], [95, 10, 1.2], [9, 33, 0.8], [37, 30, 0.9], [58, 35, 0.7], [91, 31, 0.8],
] as const;

export function AnimeBackdrop() {
  return (
    <div
      aria-hidden
      className="anime-backdrop pointer-events-none fixed inset-0 -z-10 overflow-hidden"
    >
      <svg
        className="absolute inset-0 h-full w-full"
        viewBox="0 0 1600 1000"
        preserveAspectRatio="xMidYMax slice"
      >
        <defs>
          <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#0b0a1f" />
            <stop offset="0.55" stopColor="#231a4d" />
            <stop offset="0.85" stopColor="#4a2a6b" />
            <stop offset="1" stopColor="#7a3b78" />
          </linearGradient>
          <radialGradient id="moonGlow">
            <stop offset="0" stopColor="#fff2c9" stopOpacity="0.55" />
            <stop offset="1" stopColor="#fff2c9" stopOpacity="0" />
          </radialGradient>
          <pattern id="dots" width="10" height="10" patternUnits="userSpaceOnUse">
            <circle cx="2" cy="2" r="1.1" fill="#ffffff" opacity="0.05" />
          </pattern>
        </defs>

        <rect width="1600" height="1000" fill="url(#sky)" />
        <rect width="1600" height="1000" fill="url(#dots)" />

        {STARS.map(([x, y, r], i) => (
          <circle key={i} cx={x * 16} cy={y * 10} r={r * 1.6} fill="#fff8e7" opacity={0.75} />
        ))}

        {/* Moon */}
        <circle cx="1240" cy="210" r="230" fill="url(#moonGlow)" />
        <circle cx="1240" cy="210" r="118" fill="#fff1c4" />
        <circle cx="1205" cy="185" r="18" fill="#f3dfa6" />
        <circle cx="1275" cy="245" r="12" fill="#f3dfa6" />
        <circle cx="1262" cy="170" r="8" fill="#f3dfa6" />

        {/* Far mountains */}
        <path
          d="M0 760 L180 640 L300 700 L470 560 L560 610 L640 520 L700 470 L760 520 L860 600 L1010 650 L1150 590 L1300 660 L1450 600 L1600 650 L1600 1000 L0 1000 Z"
          fill="#2d2156"
        />
        {/* Snow cap */}
        <path d="M640 520 L700 470 L760 520 L735 532 L712 515 L690 535 L668 518 Z" fill="#d9d2f5" opacity="0.85" />
        {/* Near hills */}
        <path
          d="M0 840 Q220 760 420 820 T860 800 Q1060 760 1240 830 T1600 800 L1600 1000 L0 1000 Z"
          fill="#1b1438"
        />

        {/* Torii gate on the right hill */}
        <g transform="translate(1330 735)" fill="#e2445c">
          <rect x="-92" y="-6" width="184" height="14" rx="3" />
          <rect x="-80" y="-22" width="160" height="12" rx="2" fill="#2a0f1c" />
          <rect x="-70" y="22" width="140" height="10" />
          <rect x="-58" y="-6" width="14" height="110" />
          <rect x="44" y="-6" width="14" height="110" />
          <rect x="-6" y="8" width="12" height="14" />
        </g>

        {/* City lights */}
        <g fill="#140f2c">
          <rect x="60" y="850" width="60" height="150" />
          <rect x="130" y="820" width="44" height="180" />
          <rect x="184" y="870" width="70" height="130" />
          <rect x="262" y="836" width="38" height="164" />
        </g>
        <g fill="#ffd166" opacity="0.7">
          <rect x="72" y="866" width="8" height="8" />
          <rect x="96" y="890" width="8" height="8" />
          <rect x="142" y="840" width="7" height="7" />
          <rect x="156" y="880" width="7" height="7" />
          <rect x="200" y="890" width="8" height="8" />
          <rect x="226" y="912" width="8" height="8" />
          <rect x="272" y="856" width="6" height="6" />
        </g>
        <rect x="0" y="930" width="1600" height="70" fill="#0e0b22" />

        {/* Cherry branch, top left (muted: headings scroll over it) */}
        <g opacity="0.75" transform="translate(0 40)">
          <path
            d="M-20 90 Q140 120 260 80 Q330 60 400 90 M150 108 Q200 170 280 190 M300 76 Q340 30 420 20"
            stroke="#2a1630"
            strokeWidth="11"
            fill="none"
            strokeLinecap="round"
          />
          {[
            [40, 92], [90, 112], [150, 100], [200, 90], [250, 84], [300, 70], [350, 78],
            [400, 92], [190, 150], [235, 175], [280, 190], [330, 42], [380, 26], [420, 22],
            [120, 82], [270, 60],
          ].map(([x, y], i) => (
            <g key={i} transform={`translate(${x} ${y})`}>
              <circle r="15" fill="#ffb3d1" />
              <circle r="9" cx="8" cy="-6" fill="#ffd1e4" />
              <circle r="3" fill="#e2447c" />
            </g>
          ))}
        </g>
      </svg>

      {PETALS.map((petal, i) => (
        <span
          key={i}
          className="petal"
          style={{
            left: `${petal.left}%`,
            animationDelay: `${petal.delay}s`,
            animationDuration: `${petal.duration}s`,
            scale: petal.scale,
          }}
        />
      ))}

      {/* Darken the lower scene a little so panels stand out. */}
      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-transparent to-black/30" />
    </div>
  );
}
