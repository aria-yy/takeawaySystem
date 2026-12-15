/**
 * Expressive dispatch-map atmosphere (decorative).
 * Paints with theme CSS variables so Butter / Matcha / Y2K / Stone each look different.
 */
export function GridMapBackdrop() {
  return (
    <svg
      className="fengchi-map"
      viewBox="0 0 1440 900"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="mapWash" x1="0%" y1="0%" x2="80%" y2="100%">
          <stop offset="0%" stopColor="var(--color-background-body)" />
          <stop offset="55%" stopColor="var(--color-background-muted)" />
          <stop offset="100%" stopColor="var(--color-background-body)" />
        </linearGradient>
        <filter id="softGlow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="2.2" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <pattern
          id="grid"
          width="56"
          height="56"
          patternUnits="userSpaceOnUse"
        >
          <path
            d="M 56 0 L 0 0 0 56"
            fill="none"
            stroke="var(--color-border-emphasized)"
            strokeOpacity="0.75"
            strokeWidth="1.25"
          />
        </pattern>
      </defs>

      <rect width="1440" height="900" fill="url(#mapWash)" />
      <rect width="1440" height="900" fill="url(#grid)" />

      <rect className="fengchi-block" x="760" y="140" width="220" height="160" rx="18" />
      <rect
        className="fengchi-block fengchi-block-alt"
        x="1020"
        y="220"
        width="180"
        height="140"
        rx="18"
      />
      <rect className="fengchi-block" x="820" y="420" width="200" height="150" rx="18" />
      <rect
        className="fengchi-block fengchi-block-alt"
        x="1080"
        y="480"
        width="170"
        height="130"
        rx="18"
      />

      <path
        className="fengchi-route fengchi-route-accent"
        d="M700 200 C780 220, 820 180, 870 220 S980 300, 1050 290 S1180 250, 1240 280"
        fill="none"
        filter="url(#softGlow)"
      />
      <path
        className="fengchi-route fengchi-route-secondary"
        d="M720 480 C800 460, 860 520, 940 500 S1080 470, 1160 540 S1240 620, 1300 600"
        fill="none"
      />
      <path
        className="fengchi-route fengchi-route-tertiary"
        d="M690 340 L780 360 L870 400 L960 380 L1080 420 L1180 400"
        fill="none"
      />

      <circle cx="700" cy="200" r="14" className="fengchi-poi-ring" />
      <circle cx="700" cy="200" r="7" className="fengchi-poi-core" />
      <circle cx="940" cy="500" r="14" className="fengchi-poi-ring" />
      <circle cx="940" cy="500" r="7" className="fengchi-poi-core" />
      <circle cx="1240" cy="280" r="14" className="fengchi-poi-ring" />
      <circle cx="1240" cy="280" r="7" className="fengchi-poi-core" />
      <circle cx="1160" cy="540" r="12" className="fengchi-poi-ring-soft" />
      <circle cx="1160" cy="540" r="6" className="fengchi-poi-core-soft" />

      <circle className="fengchi-rider fengchi-rider-a" cx="870" cy="220" r="9" />
      <circle className="fengchi-rider fengchi-rider-b" cx="1080" cy="470" r="9" />
    </svg>
  )
}
