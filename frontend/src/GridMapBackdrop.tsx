/** Full-bleed abstract grid-map atmosphere for the first screen (not a live map). */
export function GridMapBackdrop() {
  return (
    <svg
      className="fengchi-map"
      viewBox="0 0 1440 900"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="mapWash" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="var(--color-background-body)" />
          <stop offset="50%" stopColor="var(--color-background-muted)" />
          <stop offset="100%" stopColor="var(--color-background-body)" />
        </linearGradient>
        <pattern
          id="grid"
          width="40"
          height="40"
          patternUnits="userSpaceOnUse"
        >
          <path
            d="M 40 0 L 0 0 0 40"
            fill="none"
            stroke="var(--color-border-emphasized)"
            strokeOpacity="0.55"
            strokeWidth="1"
          />
        </pattern>
      </defs>
      <rect width="1440" height="900" fill="url(#mapWash)" />
      <rect width="1440" height="900" fill="url(#grid)" />

      <circle className="fengchi-node fengchi-node-strong" cx="420" cy="210" r="8" />
      <circle className="fengchi-node" cx="620" cy="340" r="7" />
      <circle className="fengchi-node fengchi-node-strong" cx="860" cy="190" r="8" />
      <circle className="fengchi-node" cx="1040" cy="360" r="7" />
      <circle className="fengchi-node fengchi-node-strong" cx="1240" cy="250" r="8" />
      <circle className="fengchi-node" cx="720" cy="520" r="7" />
      <circle className="fengchi-node fengchi-node-strong" cx="1120" cy="580" r="7" />
      <circle className="fengchi-node" cx="960" cy="700" r="6" />

      <path
        className="fengchi-route fengchi-route-a"
        d="M420 210 L520 270 L620 340 L760 300 L860 190 L980 280 L1040 360 L1160 310 L1240 250"
        fill="none"
      />
      <path
        className="fengchi-route fengchi-route-b"
        d="M620 340 L680 440 L720 520 L880 540 L1120 580 L960 700"
        fill="none"
      />

      <circle className="fengchi-rider fengchi-rider-a" cx="520" cy="270" r="6" />
      <circle className="fengchi-rider fengchi-rider-b" cx="880" cy="540" r="6" />
    </svg>
  )
}
