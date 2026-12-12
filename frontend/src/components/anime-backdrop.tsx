/**
 * The site-wide scenery for the pirate-adventure theme: open sky with a sun, drifting clouds and
 * gulls, an island with a palm, a sailing ship on the sea and rolling waves. Original vector art
 * (no characters, logos or scenes from any existing series). Purely decorative: fixed behind the
 * page, hidden from assistive tech and from print; motion stops under reduced-motion settings.
 */

const CLOUDS = [
  { top: 6, scale: 1.1, duration: 140, delay: -30 },
  { top: 15, scale: 0.7, duration: 110, delay: -80 },
  { top: 24, scale: 0.9, duration: 170, delay: -120 },
  { top: 10, scale: 0.6, duration: 95, delay: -10 },
] as const;

function Cloud() {
  return (
    <svg width="220" height="90" viewBox="0 0 220 90">
      <path
        d="M30 75 Q5 75 10 55 Q15 38 38 42 Q42 15 75 18 Q95 0 125 14 Q150 5 165 28 Q200 25 205 52 Q215 75 185 75 Z"
        fill="#ffffff"
        stroke="#2a1a0d"
        strokeWidth="4"
        strokeLinejoin="round"
      />
      <path d="M40 66 Q70 72 110 66" stroke="#cfe9f7" strokeWidth="6" fill="none" strokeLinecap="round" />
    </svg>
  );
}

function WaveStrip({ color, crest }: { color: string; crest: string }) {
  // Two identical halves so translating by -50% loops seamlessly.
  const half =
    "M0 30 Q50 0 100 30 T200 30 T300 30 T400 30 T500 30 T600 30 T700 30 T800 30 T900 30 T1000 30 T1100 30 T1200 30 T1300 30 T1400 30 T1500 30 T1600 30";
  return (
    <svg className="h-full w-full" viewBox="0 0 3200 120" preserveAspectRatio="none">
      {[0, 1600].map((x) => (
        <g key={x} transform={`translate(${x} 0)`}>
          <path d={`${half} L1600 120 L0 120 Z`} fill={color} />
          <path d={half} fill="none" stroke={crest} strokeWidth="5" strokeLinecap="round" />
        </g>
      ))}
    </svg>
  );
}

const RAYS = Array.from({ length: 12 }, (_, i) => {
  const a = (i * Math.PI) / 6;
  const at = (r: number) => [1330 + Math.cos(a) * r, 160 + Math.sin(a) * r].map((v) => Math.round(v));
  return [...at(110), ...at(150)];
});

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
            <stop offset="0" stopColor="#3aa8e6" />
            <stop offset="0.6" stopColor="#8fd6f7" />
            <stop offset="0.7" stopColor="#c9eefc" />
          </linearGradient>
          <linearGradient id="sea" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#2b98d6" />
            <stop offset="1" stopColor="#0c4a85" />
          </linearGradient>
          <radialGradient id="sunGlow">
            <stop offset="0" stopColor="#fff7c2" stopOpacity="0.9" />
            <stop offset="1" stopColor="#fff7c2" stopOpacity="0" />
          </radialGradient>
        </defs>

        <rect width="1600" height="1000" fill="url(#sky)" />

        {/* Sun with manga-style rays */}
        <circle cx="1330" cy="160" r="230" fill="url(#sunGlow)" />
        <g stroke="#ffe27a" strokeWidth="10" strokeLinecap="round" opacity="0.8">
          {RAYS.map(([x1, y1, x2, y2], i) => (
            <line key={i} x1={x1} y1={y1} x2={x2} y2={y2} />
          ))}
        </g>
        <circle cx="1330" cy="160" r="85" fill="#ffd94a" stroke="#2a1a0d" strokeWidth="5" />

        {/* Gulls */}
        <g stroke="#2a1a0d" strokeWidth="4" fill="none" strokeLinecap="round">
          <path d="M520 200 q14 -14 28 0 q14 -14 28 0" />
          <path d="M600 250 q10 -10 20 0 q10 -10 20 0" />
          <path d="M470 280 q8 -8 16 0 q8 -8 16 0" />
        </g>

        {/* Sea */}
        <rect y="600" width="1600" height="400" fill="url(#sea)" />
        <g stroke="#bfe8ff" strokeWidth="4" strokeLinecap="round" opacity="0.55">
          <line x1="120" y1="660" x2="200" y2="660" />
          <line x1="700" y1="700" x2="760" y2="700" />
          <line x1="980" y1="650" x2="1060" y2="650" />
          <line x1="1380" y1="720" x2="1470" y2="720" />
          <line x1="420" y1="760" x2="490" y2="760" />
        </g>

        {/* Island with a palm */}
        <g stroke="#2a1a0d" strokeWidth="5" strokeLinejoin="round">
          <path d="M60 610 Q190 520 340 610 Z" fill="#f2cf7d" />
          <path d="M130 585 Q160 540 200 548 Q250 556 290 600 Z" fill="#4caf50" />
          <path d="M215 560 Q205 480 230 420" fill="none" strokeWidth="9" />
          <path d="M230 420 Q180 400 150 430 Q190 415 230 425 Z" fill="#3c9a43" />
          <path d="M230 420 Q280 395 310 425 Q270 413 232 426 Z" fill="#3c9a43" />
          <path d="M230 420 Q215 375 245 350 Q238 390 234 422 Z" fill="#3c9a43" />
          <path d="M230 420 Q260 445 250 480 Q240 450 229 424 Z" fill="#3c9a43" />
        </g>

        {/* Sailing ship (plain sails, red pennant) */}
        <g className="ship" stroke="#2a1a0d" strokeWidth="5" strokeLinejoin="round">
          <path d="M930 640 L1270 640 L1230 705 L970 705 Z" fill="#8b5a2b" />
          <path d="M945 655 L1255 655" stroke="#5c3a1a" strokeWidth="4" />
          <circle cx="1020" cy="675" r="8" fill="#2a1a0d" />
          <circle cx="1100" cy="675" r="8" fill="#2a1a0d" />
          <circle cx="1180" cy="675" r="8" fill="#2a1a0d" />
          <line x1="1060" y1="640" x2="1060" y2="430" strokeWidth="8" />
          <line x1="1170" y1="640" x2="1170" y2="480" strokeWidth="7" />
          <path
            d="M985 460 Q1060 440 1135 460 Q1145 525 1135 590 Q1060 575 985 590 Q975 525 985 460 Z"
            fill="#fff6e0"
          />
          <path d="M982 520 Q1060 505 1138 520" fill="none" stroke="#c81f33" strokeWidth="12" />
          <path
            d="M1115 505 Q1170 492 1225 505 Q1232 555 1225 605 Q1170 595 1115 605 Q1108 555 1115 505 Z"
            fill="#fff6e0"
          />
          <path d="M1060 430 L1060 400 L1110 412 L1060 424" fill="#c81f33" />
        </g>
      </svg>

      {CLOUDS.map((cloud, i) => (
        <div
          key={i}
          className="cloud"
          style={{
            top: `${cloud.top}%`,
            scale: cloud.scale,
            animationDuration: `${cloud.duration}s`,
            animationDelay: `${cloud.delay}s`,
          }}
        >
          <Cloud />
        </div>
      ))}

      {/* Rolling waves along the bottom of the screen */}
      <div className="wave-band bottom-10 h-20" style={{ animationDuration: "38s" }}>
        <WaveStrip color="#1f78bd" crest="#bfe8ff" />
      </div>
      <div className="wave-band -bottom-2 h-20" style={{ animationDuration: "24s" }}>
        <WaveStrip color="#0f5596" crest="#ffffff" />
      </div>
    </div>
  );
}
