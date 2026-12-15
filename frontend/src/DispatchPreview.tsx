/**
 * Readable mini city map inside the preview window (streets, blocks, pins, route).
 * Not page wallpaper.
 */
function CityStreetMap() {
  return (
    <svg
      className="fengchi-city-map"
      viewBox="0 0 640 480"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
    >
      <defs>
        <filter id="pinShadow" x="-40%" y="-40%" width="180%" height="180%">
          <feDropShadow dx="0" dy="1.5" stdDeviation="1.5" floodOpacity="0.25" />
        </filter>
        <marker
          id="arrow"
          viewBox="0 0 10 10"
          refX="9"
          refY="5"
          markerWidth="7"
          markerHeight="7"
          orient="auto-start-reverse"
        >
          <path d="M 0 0 L 10 5 L 0 10 z" className="fengchi-route-arrow" />
        </marker>
      </defs>

      <rect width="640" height="480" className="fengchi-map-ground" />

      <ellipse cx="545" cy="78" rx="58" ry="36" className="fengchi-map-park" />
      <path
        d="M20 400 C100 378, 160 428, 240 408 S360 368, 440 388 S560 438, 620 418 L620 460 L20 460 Z"
        className="fengchi-map-water"
      />

      <rect x="70" y="50" width="100" height="80" rx="6" className="fengchi-map-block" />
      <rect x="200" y="46" width="120" height="64" rx="6" className="fengchi-map-block alt" />
      <rect x="360" y="58" width="95" height="90" rx="6" className="fengchi-map-block" />
      <rect x="70" y="175" width="85" height="100" rx="6" className="fengchi-map-block alt" />
      <rect x="190" y="168" width="140" height="72" rx="6" className="fengchi-map-block" />
      <rect x="370" y="195" width="110" height="88" rx="6" className="fengchi-map-block alt" />
      <rect x="520" y="175" width="75" height="110" rx="6" className="fengchi-map-block" />
      <rect x="80" y="325" width="130" height="62" rx="6" className="fengchi-map-block" />
      <rect x="250" y="305" width="100" height="78" rx="6" className="fengchi-map-block alt" />
      <rect x="400" y="335" width="120" height="50" rx="6" className="fengchi-map-block" />

      <g className="fengchi-map-streets">
        <path d="M40 155 H600" />
        <path d="M40 295 H600" />
        <path d="M175 30 V450" />
        <path d="M345 30 V450" />
        <path d="M505 30 V360" />
        <path d="M40 90 H175" />
        <path d="M345 255 H505" />
      </g>
      <g className="fengchi-map-lanes">
        <path d="M40 155 H600" />
        <path d="M40 295 H600" />
        <path d="M175 30 V450" />
        <path d="M345 30 V450" />
      </g>

      <text x="360" y="148" className="fengchi-map-label">
        中环路
      </text>
      <text x="210" y="286" className="fengchi-map-label">
        东大街
      </text>
      <text x="188" y="210" className="fengchi-map-label" transform="rotate(-90 188 210)">
        骑行巷
      </text>

      {/* Route: 商家 → 沿街 → 顾客；终点略早于针脚，露出箭头 */}
      <path
        className="fengchi-map-route"
        d="M210 120 L210 155 L280 155 L280 295 L430 295 L430 348"
        fill="none"
        markerEnd="url(#arrow)"
      />

      <g transform="translate(210 100)" filter="url(#pinShadow)">
        <path
          d="M0 -22 C10 -22 18 -12 18 0 C18 10 0 24 0 24 C0 24 -18 10 -18 0 C-18 -12 -10 -22 0 -22 Z"
          className="fengchi-map-pin merchant"
        />
        <circle cy="-6" r="5" className="fengchi-map-pin-hole" />
      </g>
      <rect x="188" y="48" width="44" height="17" rx="4" className="fengchi-map-tag-bg" />
      <text x="210" y="60" textAnchor="middle" className="fengchi-map-tag">
        商家
      </text>

      <g transform="translate(430 368)" filter="url(#pinShadow)">
        <path
          d="M0 -22 C10 -22 18 -12 18 0 C18 10 0 24 0 24 C0 24 -18 10 -18 0 C-18 -12 -10 -22 0 -22 Z"
          className="fengchi-map-pin customer"
        />
        <circle cy="-6" r="5" className="fengchi-map-pin-hole" />
      </g>
      <rect x="388" y="392" width="44" height="17" rx="4" className="fengchi-map-tag-bg" />
      <text x="410" y="404" textAnchor="middle" className="fengchi-map-tag">
        顾客
      </text>

      <g className="fengchi-map-rider" transform="translate(260 155)">
        <circle r="14" className="fengchi-map-rider-halo" />
        <circle r="9" className="fengchi-map-rider-core" />
      </g>
      <rect x="276" y="162" width="40" height="17" rx="4" className="fengchi-map-tag-bg" />
      <text x="296" y="174" textAnchor="middle" className="fengchi-map-tag">
        骑手
      </text>

      <g transform="translate(585 430)">
        <circle r="16" className="fengchi-map-compass" />
        <path d="M0 -10 L3.5 3.5 L0 0.5 L-3.5 3.5 Z" className="fengchi-map-compass-n" />
        <text y="26" textAnchor="middle" className="fengchi-map-compass-label">
          N
        </text>
      </g>
    </svg>
  )
}

export function DispatchPreview() {
  return (
    <aside className="fengchi-preview" aria-hidden="true">
      <div className="fengchi-preview-chrome">
        <div className="fengchi-preview-dots">
          <span />
          <span />
          <span />
        </div>
        <div className="fengchi-preview-title">调度大屏 · 城区配送地图</div>
      </div>

      <div className="fengchi-preview-body">
        <div className="fengchi-preview-map">
          <CityStreetMap />
        </div>

        <div className="fengchi-preview-rail">
          <div className="fengchi-preview-rail-head">进行中订单</div>
          <div className="fengchi-preview-row">
            <span className="fengchi-preview-badge is-warn">临近</span>
            <span className="fengchi-preview-row-text">O-1002 · 蜂巢简餐</span>
          </div>
          <div className="fengchi-preview-row">
            <span className="fengchi-preview-badge is-ok">在途</span>
            <span className="fengchi-preview-row-text">O-1003 · 东门咖啡</span>
          </div>
          <div className="fengchi-preview-row">
            <span className="fengchi-preview-badge is-idle">待派</span>
            <span className="fengchi-preview-row-text">O-1001 · 石板面馆</span>
          </div>
          <div className="fengchi-preview-legend">
            <span>
              <i className="lg merchant" />
              商家
            </span>
            <span>
              <i className="lg rider" />
              骑手
            </span>
            <span>
              <i className="lg customer" />
              顾客
            </span>
          </div>
        </div>
      </div>
    </aside>
  )
}
