/**
 * Product-preview mock for the first screen (inspired by logistics/admin
 * landings such as WareTrack-Pro / FleetPulse — UI chrome, not a blueprint grid).
 */
export function DispatchPreview() {
  return (
    <aside className="fengchi-preview" aria-hidden="true">
      <div className="fengchi-preview-chrome">
        <div className="fengchi-preview-dots">
          <span />
          <span />
          <span />
        </div>
        <div className="fengchi-preview-title">调度大屏 · 预览</div>
      </div>

      <div className="fengchi-preview-body">
        <div className="fengchi-preview-map">
          <div className="fengchi-preview-glow fengchi-preview-glow-a" />
          <div className="fengchi-preview-glow fengchi-preview-glow-b" />
          <div className="fengchi-preview-path fengchi-preview-path-a" />
          <div className="fengchi-preview-path fengchi-preview-path-b" />
          <div className="fengchi-preview-pin fengchi-preview-pin-a" />
          <div className="fengchi-preview-pin fengchi-preview-pin-b" />
          <div className="fengchi-preview-pin fengchi-preview-pin-c" />
          <div className="fengchi-preview-rider" />
        </div>

        <div className="fengchi-preview-rail">
          <div className="fengchi-preview-row">
            <span className="fengchi-preview-badge is-warn">临近</span>
            <span className="fengchi-preview-row-text">O-1002 · 蜂巢简餐</span>
          </div>
          <div className="fengchi-preview-row">
            <span className="fengchi-preview-badge is-ok">在途</span>
            <span className="fengchi-preview-row-text">O-1003 · 网格咖啡</span>
          </div>
          <div className="fengchi-preview-row">
            <span className="fengchi-preview-badge is-idle">待派</span>
            <span className="fengchi-preview-row-text">O-1001 · 石板面馆</span>
          </div>
        </div>
      </div>
    </aside>
  )
}
