import { useEffect, useMemo, useRef, useState } from 'react'
import { HStack } from '@astryxdesign/core/HStack'
import { Button } from '@astryxdesign/core/Button'
import {
  Check, Crosshair, Grid3x3, House, MapPin, Minus, Moped, Navigation, Pause, Play, Plus, Store,
} from 'lucide-react'
import { MetricsStrip } from './MetricsStrip'
import { loadAMap, type AMapNS } from './amap'
import { lngLatToAtlas, looksLikeGeo, MAP_H, MAP_W } from './geo'
import { isDeliveringStage, orderLabel, pointAlong, type Order, type Place, type Point, type Rider } from './scenario'

const GRID_COLS = 20
const GRID_ROWS = 16
const asset = (path: string) => `${import.meta.env.BASE_URL}${path.replace(/^\//, '')}`

function at([x, y]: Point) {
  return { left: `${x / 10}%`, top: `${y / 8}%` }
}

/** 高德地图分支：真实福田地图 + 覆盖物（markers/polyline）。 */
function AMapView({ order, fleet, riders, places, progress, overlayKey, onSelect, onFailed }: {
  order: Order
  fleet: Order[]
  riders: Rider[]
  places: Place[]
  /** 被选中订单的回放进度（驱动骑手 marker） */
  progress: number
  /** 覆盖物数据签名：变化时才重建覆盖物 */
  overlayKey: string
  onSelect: (order: Order) => void
  onFailed: () => void
}) {
  const hostRef = useRef<HTMLElement | null>(null)
  const mapRef = useRef<any>(null)
  const riderMarkerRef = useRef<any>(null)
  const lastOrderIdRef = useRef<number | null>(null)
  const dataRef = useRef({ order, fleet, riders, places })
  dataRef.current = { order, fleet, riders, places }
  const selectRef = useRef(onSelect)
  selectRef.current = onSelect
  const [ready, setReady] = useState<{ AMap: AMapNS; map: any } | null>(null)

  useEffect(() => {
    let cancelled = false
    loadAMap().then(AMap => {
      if (cancelled) return
      if (!AMap || !hostRef.current) {
        onFailed()
        return
      }
      // 注意：AMap 2.0 的直接元素入参要求 HTMLDivElement，
      // 对 <section> 会抛 "Map container div not exist"；传 id 字符串则无此限制。
      // 不设 mapStyle：默认样式带全部地名/路名标注（whitesmoke 等灰白主题会隐藏标注）。
      const map = new AMap.Map('amap-host-container', {
        viewMode: '2D',
        zoom: 13,
        center: [114.07, 22.535],
      })
      mapRef.current = map
      map.add(new AMap.Scale())
      // DEV 环境暴露句柄，便于调试与演示时排查（生产构建不含）
      if (import.meta.env.DEV) (window as any).__amap = map
      setReady({ AMap, map })
    })
    return () => {
      cancelled = true
      // DispatchMap 按订单 key 重挂载：销毁旧地图实例，避免泄漏
      try { mapRef.current?.destroy?.() } catch { /* 已销毁则忽略 */ }
      mapRef.current = null
    }
    // onFailed 通过 ref 稳定引用，避免 effect 反复重建地图
    // eslint-disable-next-line react-hooks/exhaustive-deps -- oxlint
  }, [])

  useEffect(() => {
    if (!ready || !hostRef.current) return
    const { AMap, map } = ready
    const { order, fleet, riders, places } = dataRef.current
    map.clearMap()
    const others = fleet.filter(item =>
      item.rider && item.id !== order.id && isDeliveringStage(item.stage) && looksLikeGeo(item.route))
    // 选中订单路线高亮：白描边 + 蓝色主线 + 方向箭头；其它订单一律弱化为灰色细线
    const selectedOverlays: any[] = []
    for (const item of [order, ...others]) {
      const selected = item.id === order.id
      const path = item.route.map(point => new AMap.LngLat(point[0], point[1]))
      if (selected) {
        const casing = new AMap.Polyline({
          path,
          strokeColor: '#ffffff',
          strokeWeight: 9,
          strokeOpacity: 0.9,
          showShadow: true,
        })
        const core = new AMap.Polyline({
          path,
          strokeColor: '#2563eb',
          strokeWeight: 5.5,
          strokeOpacity: 0.95,
          showDir: true,
          lineJoin: 'round',
        })
        map.add(casing)
        map.add(core)
        selectedOverlays.push(casing, core)
      } else {
        map.add(new AMap.Polyline({
          path,
          strokeColor: '#94a3b8',
          strokeWeight: 3,
          strokeOpacity: 0.3,
          lineJoin: 'round',
        }))
      }
    }
    // 商家/送达 pins：图标与图例一致——取餐点=橙色店铺、送达点=绿色房子（描边风格）
    const pin = (point: Point, pickup: boolean, title: string) => new AMap.Marker({ anchor: 'center',
      position: new AMap.LngLat(point[0], point[1]),
      title,
      content: `<i class="amap-pin ${pickup ? 'pickup' : 'dropoff'}" style="color:${pickup ? '#ea580c' : '#16a34a'};border-color:${pickup ? '#ea580c' : '#16a34a'}">${pickup
        ? '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8l2-4h14l2 4"/><path d="M3 8c0 1.6 1.2 2.6 2.67 2.6 1.46 0 2.66-1 2.66-2.6 0 1.6 1.2 2.6 2.67 2.6 1.46 0 2.67-1 2.67-2.6 0 1.6 1.2 2.6 2.66 2.6C19.8 10.6 21 9.6 21 8"/><path d="M5 10.6V20h14v-9.4"/><path d="M9 20v-5h6v5"/></svg>'
        : '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/></svg>'}</i>`,
    })
    map.add(pin(order.route[0], true, order.shop))
    map.add(pin(order.route[order.route.length - 1], false, order.address))
    // 选中骑手（marker 存 ref，由回放进度单独驱动；iconfont 骑手 SVG + 脉冲光圈）
    if (order.rider) {
      const position = pointAlong(order.route, progress)
      riderMarkerRef.current = new AMap.Marker({ anchor: 'center',
        position: new AMap.LngLat(position[0], position[1]),
        title: order.rider,
        content: `<div class="amap-rider-move"><i class="amap-pulse"></i><img class="amap-rider-img" src="${asset('qishou.svg')}" alt=""></div>`,
      })
      map.add(riderMarkerRef.current)
    } else {
      riderMarkerRef.current = null
    }
    // 其它骑手与空闲骑手
    for (const item of others) {
      map.add(new AMap.Marker({ anchor: 'center',
        position: new AMap.LngLat(...pointAlong(item.route, item.progress) as [number, number]),
        title: `${item.rider} · #${orderLabel(item)}`,
        content: `<img class="amap-rider-img amap-ghost" src="${asset('qishou.svg')}" alt="">`,
      }))
      map.add(new AMap.Marker({ anchor: 'center',
        position: new AMap.LngLat(...pointAlong(item.route, item.progress) as [number, number]),
        title: `查看${item.rider}的配送路线`,
        content: `<button class="amap-hit" data-order="${item.id}"><i style="color:#ea580c"><svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M19 7h-3V5h3zM9 3h6v2H9zM5 11l4-5h6l4 5h-4l-2 3H9l-2-3zM3 18h18v2H3z"/></svg></i></button>`,
      }))
    }
    for (const rider of riders) {
      if (!looksLikeGeo([rider.anchor])) continue
      const busy = fleet.some(item => item.rider === rider.name && isDeliveringStage(item.stage))
      if (!busy) {
        map.add(new AMap.Marker({ anchor: 'center',
          position: new AMap.LngLat(rider.anchor[0], rider.anchor[1]),
          title: `空闲骑手 ${rider.name}`,
          content: `<img class="amap-rider-img amap-idle" src="${asset('qishou.svg')}" alt="">`,
        }))
      }
    }
    // 商家分布（背景信息）
    for (const place of places) {
      if (!looksLikeGeo([place.point])) continue
      map.add(new AMap.Marker({ anchor: 'center',
        position: new AMap.LngLat(place.point[0], place.point[1]),
        title: place.name,
        content: '<i class="amap-pin merchant-dot" style="color:#94a3b8;opacity:.45"><svg width="8" height="8" viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="12" r="6"/></svg></i>',
      }))
    }
    // 仅在切换选中订单（或首次就绪）时适配视野，不抢占用户的缩放/平移
    if (lastOrderIdRef.current !== order.id) {
      lastOrderIdRef.current = order.id
      // 视野聚焦到选中订单的路线与起终点（而非全城所有覆盖物），
      // 保证「点哪个订单就看得到哪条路线」
      const focus = selectedOverlays.length ? selectedOverlays : undefined
      map.setFitView(focus, false, [80, 80, 80, 80])
      // 适配后过于宏观时会没有地名标注（z14 以下标注稀疏），钳到 15 保证可读
      if (map.getZoom() < 15) map.setZoom(15)
    }
    // 点击透传：选中其它骑手订单
    const host = hostRef.current
    const handler = (event: Event) => {
      const target = (event.target as HTMLElement).closest('.amap-hit') as HTMLElement | null
      const id = target?.dataset.order
      if (!id) return
      const item = dataRef.current.fleet.find(candidate => String(candidate.id) === id)
      if (item) selectRef.current(item)
    }
    host.addEventListener('click', handler)
    return () => host.removeEventListener('click', handler)
    // overlayKey（数据签名）变化时重建覆盖物；回放进度单独驱动 marker
  }, [ready, overlayKey])

  // 回放进度驱动选中骑手 marker（不重建覆盖物）
  useEffect(() => {
    const marker = riderMarkerRef.current
    if (!ready || !marker) return
    const { order } = dataRef.current
    if (!order.rider) return
    const position = pointAlong(order.route, progress)
    marker.setPosition(new ready.AMap.LngLat(position[0], position[1]))
  }, [ready, progress])

  return (
    <section className="amap-host" id="amap-host-container" ref={hostRef} aria-label="高德地图：深圳福田配送实况" />
  )
}

function AddressPin({ pickup, order }: { pickup?: boolean; order: Order }) {
  const Icon = pickup ? Store : House
  const point = pickup ? order.route[0] : order.route[order.route.length - 1]
  const neighbor = pickup ? order.route[1] : order.route[order.route.length - 2]
  return (
    <strong className={`pin ${pickup ? 'pickup' : 'dropoff'}`}
      style={at(point)}>
      <Icon size={21} />
      <b className={neighbor[1] < point[1] - 60 && point[1] < 450 ? 'below' : undefined}>
        {pickup ? order.shop.split('（')[0] : order.address.split(' ')[0]}
      </b>
    </strong>
  )
}

type Playback = 'idle' | 'playing' | 'paused' | 'finished'

function RouteControl({ order, onPlay, playback }: {
  order: Order; onPlay: () => void; playback: Playback
}) {
  const labels = {
    idle: order.rider ? '路线回放' : '路线预演',
    playing: '暂停回放', paused: '继续回放', finished: '重新播放',
  }
  return (
    <footer className="route-info">
      <HStack gap={3} align="center">
        <i className="rider-icon"><Moped size={26} /></i>
        <section><small>{order.rider ? `配送骑手 · #${orderLabel(order)}` : '待派单'}</small>
          <strong>{order.rider ?? `#${orderLabel(order)}`}</strong>
        </section>
      </HStack>
      <section><small>配送距离</small><strong>{order.km} km</strong></section>
      {order.pickupEta && (
        <section><small>预计取餐</small><strong>{order.pickupEta}</strong></section>
      )}
      <section><small>{order.eta ? '预计送达' : '承诺送达'}</small>
        <strong>{order.eta ?? order.due}</strong></section>
      <Button
        label={labels[playback]}
        variant="primary" size="lg" icon={playback === 'playing' ? <Pause size={16} /> : <Play size={16} fill="currentColor" />}
        onClick={onPlay}
      />
    </footer>
  )
}

function GridLayer() {
  const lines = useMemo(() => {
    const vertical = Array.from({ length: GRID_COLS + 1 }, (_, i) => {
      const x = (i / GRID_COLS) * MAP_W
      return `M${x} 0 V${MAP_H}`
    })
    const horizontal = Array.from({ length: GRID_ROWS + 1 }, (_, i) => {
      const y = (i / GRID_ROWS) * MAP_H
      return `M0 ${y} H${MAP_W}`
    })
    return [...vertical, ...horizontal].join(' ')
  }, [])
  return (
    <svg className="grid-layer" viewBox={`0 0 ${MAP_W} ${MAP_H}`} preserveAspectRatio="none" aria-hidden="true">
      <path d={lines} className="grid-lines" />
    </svg>
  )
}

export function DispatchMap({ order, fleet, riders = [], places = [], onSelect, wide = false, showMetrics = false }: {
  order: Order
  fleet: Order[]
  riders?: Rider[]
  places?: Place[]
  onSelect: (order: Order) => void
  wide?: boolean
  showMetrics?: boolean
}) {
  const orderIsGeo = looksLikeGeo(order.route)
  const useAmap = orderIsGeo
  const [zoom, setZoom] = useState(1)
  const [progress, setProgress] = useState(order.progress)
  const [playback, setPlayback] = useState<Playback>('idle')
  const [offset, setOffset] = useState(0)
  const [gridOn, setGridOn] = useState(wide)
  const [fleetTick, setFleetTick] = useState(0)
  const [amapFailed, setAmapFailed] = useState(false)

  // 网格坐标：经纬度线性投影回 atlas
  const toAtlas = (route: Point[]) => route.map(point => (looksLikeGeo([point]) ? lngLatToAtlas(point) : point))
  const route = toAtlas(order.route)

  useEffect(() => {
    if (playback !== 'playing') return
    const start = performance.now()
    let frame: number
    function tick(now: number) {
      const next = Math.min(1, offset + (now - start) / 12000)
      setProgress(next)
      if (next === 1) setPlayback('finished')
      else frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [offset, playback])

  // 大屏：多骑手沿各自路线缓动，形成调度过程动画
  useEffect(() => {
    if (!wide) return
    let frame: number
    const start = performance.now()
    function tick(now: number) {
      setFleetTick(((now - start) / 18000) % 1)
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [wide])

  // 展示进度：回放时用回放进度；闲置时跟随服务器实时进度（轮询更新），
  // 骑手 marker 在地图上连续移动而非停在旧值
  const displayProgress = playback === 'idle' ? Math.max(order.progress || 0, 0.04) : progress
  const position = pointAlong(route, displayProgress)
  const focus = order.rider || playback !== 'idle' ? position : pointAlong(route, 0.5)
  const direction = pointAlong(route, Math.min(1, displayProgress + 0.01))
  const heading = Math.atan2(direction[1] - position[1], direction[0] - position[0])
  const others = fleet.filter(item => item.rider && item.id !== order.id && isDeliveringStage(item.stage))
  const idleRiders = riders.filter(rider =>
    !fleet.some(item => item.rider === rider.name && isDeliveringStage(item.stage)))
  // 覆盖物数据签名：订单状态/进度、骑手列表变化时才重建 AMap 覆盖物（避免每 5s 轮询整图闪烁）
  const overlayKey = useMemo(() => [
    order.id,
    fleet.map(item => `${item.id}:${item.stage}:${item.rider ?? ''}:${item.progress}`).join(','),
    riders.map(rider => `${rider.id ?? rider.name}:${rider.anchor.join(',')}:${rider.status ?? ''}`).join(','),
    places.map(place => `${place.id ?? place.name}:${place.point.join(',')}`).join(','),
  ].join('|'), [order.id, fleet, riders, places])

  return (
    <section className={`map${wide ? ' map-wide' : ''}`} aria-label={`订单 ${order.id} 配送地图：${order.shop} 至 ${order.address}`}>
      {useAmap ? (
        amapFailed ? (
          <>
            <AtlasLayer
              order={order} route={route} places={placesAtlas(places)}
              others={others} wide={wide} gridOn={gridOn} zoom={zoom} focus={focus}
              fleetTick={fleetTick} progress={displayProgress} position={position} heading={heading}
              playback={playback} onSelect={onSelect} idleRiders={idleRiders}
            />
            <p className="banner map-degrade" role="status">
              高德地图不可用（未配置 Key 或网络受限），已降级为网格示意模式。
            </p>
          </>
        ) : (
          <AMapView
            order={order} fleet={fleet} riders={riders} places={places}
            progress={displayProgress} overlayKey={overlayKey}
            onSelect={onSelect} onFailed={() => setAmapFailed(true)}
          />
        )
      ) : (
        <AtlasLayer
          order={order} route={route} places={placesAtlas(places)}
          others={others} wide={wide} gridOn={gridOn} zoom={zoom} focus={focus}
          fleetTick={fleetTick} progress={displayProgress} position={position} heading={heading}
          playback={playback} onSelect={onSelect} idleRiders={idleRiders}
        />
      )}
      <header className="map-key">
        <strong><MapPin size={17} />{useAmap && !amapFailed ? '深圳福田 · 高德地图' : gridOn ? '网格示意' : '福田区'}</strong>
        <small><Store size={16} />取餐点</small>
        <small><House size={16} />送达点</small>
        <small><Moped size={18} />骑手</small>
      </header>
      {showMetrics && <MetricsStrip orders={fleet} />}
      {!useAmap && (
        <aside className="zoom">
          <button type="button" aria-label={gridOn ? '关闭网格' : '显示网格'} aria-pressed={gridOn}
            onClick={() => setGridOn(value => !value)}><Grid3x3 /></button>
          <button aria-label="放大" disabled={zoom >= 2} onClick={() => setZoom(zoom + .25)}><Plus /></button>
          <button aria-label="缩小" disabled={zoom <= 1} onClick={() => setZoom(zoom - .25)}><Minus /></button>
          <button aria-label="还原视野" disabled={zoom === 1} onClick={() => setZoom(1)}><Crosshair /></button>
        </aside>
      )}
      <RouteControl order={order} playback={playback}
        onPlay={() => {
          if (playback === 'playing') {
            setOffset(progress)
            setPlayback('paused')
          } else {
            if (playback !== 'paused') {
              setProgress(0)
              setOffset(0)
            }
            setPlayback('playing')
          }
        }} />
    </section>
  )
}

/** 网格 atlas 渲染（本地仿真模式 + 高德降级模式共用）。 */
function AtlasLayer({ order, route, places, others, wide, gridOn, zoom, focus,
  fleetTick, progress, position, heading, playback, onSelect, idleRiders }: {
  order: Order
  route: Point[]
  places: Array<{ name: string; point: Point }>
  others: Order[]
  wide: boolean
  gridOn: boolean
  zoom: number
  focus: Point
  fleetTick: number
  progress: number
  position: Point
  heading: number
  playback: Playback
  onSelect: (order: Order) => void
  idleRiders: Rider[]
}) {
  const isGeo = looksLikeGeo(order.route)
  return (
    <section className="atlas" style={{
      width: `${zoom * 100}%`, height: `${zoom * 100}%`,
      left: `${(1 - zoom) * focus[0] / 10}%`, top: `${(1 - zoom) * focus[1] / 8}%`,
      backgroundImage: `url(${asset('jiangwan.svg')})`,
    }}>
      {gridOn && <GridLayer />}
      {places.map(({ name, point }) => (
        <small className="place" key={name} style={at(point)}>{name}</small>
      ))}
      <svg viewBox={`0 0 ${MAP_W} ${MAP_H}`} preserveAspectRatio="none" aria-hidden="true">
        <g strokeLinejoin="round" strokeLinecap="round" fill="none">
          {wide && others.filter(item => looksLikeGeo(item.route) === isGeo).map(item => (
            <g key={`ghost-${item.id}`} className="ghost-route">
              <polyline points={toAtlasPoints(item.route).join(' ')} stroke="white" strokeWidth="8" />
              <polyline points={toAtlasPoints(item.route).join(' ')} stroke="currentColor" strokeWidth="3.5" opacity="0.35" />
            </g>
          ))}
          <polyline points={route.join(' ')} stroke="white" strokeWidth="12" />
          <polyline points={route.join(' ')} stroke="currentColor" strokeWidth="7" />
          <polyline points={route.join(' ')} pathLength="100" stroke="white" strokeWidth="2.5"
            strokeDasharray=".7 4.3" />
        </g>
      </svg>
      {playback === 'idle' && others.filter(item => looksLikeGeo(item.route) === isGeo).map(item => {
        const base = item.progress
        const animated = wide ? Math.min(1, base + fleetTick * (1 - base) * 0.55) : base
        return (
          <button type="button" key={item.id} className="other-rider"
            aria-label={`查看${item.rider}的配送路线`} style={at(pointAlong(toAtlasPoints(item.route), animated))}
            onClick={() => onSelect(item)}><Moped size={20} /></button>
        )
      })}
      {wide && idleRiders.map(rider => (
        <i key={rider.name} className="idle-rider"
          style={at(looksLikeGeo([rider.anchor]) ? lngLatToAtlas(rider.anchor) : rider.anchor)}
          aria-label={`空闲骑手 ${rider.name}`}>
          <Moped size={18} />
        </i>
      ))}
      <AddressPin order={order} pickup />
      <AddressPin order={order} />
      {progress > 0 && (
        <i className={progress === 1 ? 'moving arrived' : 'moving'} style={at(position)}>
          {order.rider ? <Moped size={25} /> : <Navigation size={21} />}
          {progress === 1 ? <Check size={14} aria-label="回放完毕" /> :
            <em style={{ rotate: `${heading}rad` }} />}
        </i>
      )}
    </section>
  )
}

function toAtlasPoints(route: Point[]): Point[] {
  return route.map(point => (looksLikeGeo([point]) ? lngLatToAtlas(point) : point))
}

function placesAtlas(places: Place[]): Array<{ name: string; point: Point }> {
  return places
    .filter(place => looksLikeGeo([place.point]))
    .map(place => ({ name: place.name, point: lngLatToAtlas(place.point) }))
}
