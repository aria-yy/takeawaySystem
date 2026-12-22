import { useEffect, useMemo, useState } from 'react'
import { HStack } from '@astryxdesign/core/HStack'
import { Button } from '@astryxdesign/core/Button'
import {
  Check, Crosshair, Grid3x3, House, MapPin, Minus, Moped, Navigation, Pause, Play, Plus, Store,
} from 'lucide-react'
import { MetricsStrip } from './MetricsStrip'
import { polylineKm } from './atlas'
import { displayRoute } from './jiangwanRoads'
import { orderLabel, pointAlong, type Order, type Point, type Rider } from './scenario'

const places = [
  ['江湾大学', 297, 99], ['科技园', 672, 91], ['南湖公园', 771, 150],
  ['长宁路', 245, 192, 5], ['文教路', 378, 246, -78], ['翠苑小区', 91, 301],
  ['中央公园', 455, 274], ['中山路', 624, 319, -13], ['东华广场', 701, 368],
  ['滨江路', 424, 519, -8], ['江 湾 河', 586, 440], ['春晓公园', 463, 578],
  ['科创大厦', 884, 161], ['文化中心', 143, 620], ['文心路', 190, 561, -10],
  ['长青里', 775, 652], ['环城高架', 582, 669, 25], ['南岸路', 637, 560, 60],
  ['望江路', 819, 349, -80], ['医院', 938, 351], ['湖滨路', 509, 217, 5],
] as const

const GRID_COLS = 20
const GRID_ROWS = 16
const MAP_W = 1000
const MAP_H = 800
const asset = (path: string) => `${import.meta.env.BASE_URL}${path.replace(/^\//, '')}`

function at([x, y]: Point) {
  return { left: `${x / 10}%`, top: `${y / 8}%` }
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
      <section><small>配送距离</small><strong>{polylineKm(displayRoute(order.route))} km</strong></section>
      <section><small>{order.eta ? '预计送达' : '要求送达'}</small>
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

export function DispatchMap({ order, fleet, riders = [], onSelect, wide = false, showMetrics = false }: {
  order: Order
  fleet: Order[]
  riders?: Rider[]
  onSelect: (order: Order) => void
  wide?: boolean
  showMetrics?: boolean
}) {
  const [zoom, setZoom] = useState(1)
  const [progress, setProgress] = useState(order.progress)
  const [playback, setPlayback] = useState<Playback>('idle')
  const [offset, setOffset] = useState(0)
  const [gridOn, setGridOn] = useState(wide)
  const [fleetTick, setFleetTick] = useState(0)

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

  const drawn = displayRoute(order.route)
  const position = pointAlong(drawn, progress)
  const focus = order.rider || playback !== 'idle' ? position : pointAlong(drawn, 0.5)
  const direction = pointAlong(drawn, Math.min(1, progress + 0.01))
  const heading = Math.atan2(direction[1] - position[1], direction[0] - position[0])
  const others = fleet.filter(item => item.rider && item.id !== order.id && item.stage === '配送中')
  const idleRiders = riders.filter(rider =>
    !fleet.some(item => item.rider === rider.name && item.stage === '配送中'))

  return (
    <section className={`map${wide ? ' map-wide' : ''}`} aria-label={`订单 ${order.id} 配送地图：${order.shop} 至 ${order.address}`}>
      <section className="atlas" style={{
        width: `${zoom * 100}%`, height: `${zoom * 100}%`,
        left: `${(1 - zoom) * focus[0] / 10}%`, top: `${(1 - zoom) * focus[1] / 8}%`,
        backgroundImage: `url(${asset('jiangwan.svg')})`,
      }}>
        {gridOn && <GridLayer />}
        {places.map(([label, x, y, angle]) => (
          <small className="place" key={label} style={{ ...at([x, y]), rotate: `${angle ?? 0}deg` }}>
            {label}
          </small>
        ))}
        <svg viewBox={`0 0 ${MAP_W} ${MAP_H}`} preserveAspectRatio="none" aria-hidden="true">
          <g strokeLinejoin="round" strokeLinecap="round" fill="none">
            {wide && others.map(item => {
              const ghost = displayRoute(item.route)
              return (
              <g key={`ghost-${item.id}`} className="ghost-route">
                <polyline points={ghost.join(' ')} stroke="white" strokeWidth="8" />
                <polyline points={ghost.join(' ')} stroke="currentColor" strokeWidth="3.5" opacity="0.35" />
              </g>
              )
            })}
            <polyline points={drawn.join(' ')} stroke="white" strokeWidth="12" />
            <polyline points={drawn.join(' ')} stroke="currentColor" strokeWidth="7" />
            <polyline points={drawn.join(' ')} pathLength="100" stroke="white" strokeWidth="2.5"
              strokeDasharray=".7 4.3" />
          </g>
        </svg>
        {playback === 'idle' && others.map(item => {
          const base = item.progress
          const animated = wide ? Math.min(1, base + fleetTick * (1 - base) * 0.55) : base
          return (
            <button type="button" key={item.id} className="other-rider"
              aria-label={`查看${item.rider}的配送路线`} style={at(pointAlong(displayRoute(item.route), animated))}
              onClick={() => onSelect(item)}><Moped size={20} /></button>
          )
        })}
        {wide && idleRiders.map(rider => (
          <i key={rider.name} className="idle-rider" style={at(rider.anchor)} aria-label={`空闲骑手 ${rider.name}`}>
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
      <header className="map-key">
        <strong><MapPin size={17} />{gridOn ? '网格仿真' : '江湾区'}</strong>
        <small><Store size={16} />取餐点</small>
        <small><House size={16} />送达点</small>
        <small><Moped size={18} />骑手</small>
      </header>
      {showMetrics && <MetricsStrip orders={fleet} />}
      <aside className="zoom">
        <button type="button" aria-label={gridOn ? '关闭网格' : '显示网格'} aria-pressed={gridOn}
          onClick={() => setGridOn(value => !value)}><Grid3x3 /></button>
        <button aria-label="放大" disabled={zoom >= 2} onClick={() => setZoom(zoom + .25)}><Plus /></button>
        <button aria-label="缩小" disabled={zoom <= 1} onClick={() => setZoom(zoom - .25)}><Minus /></button>
        <button aria-label="还原视野" disabled={zoom === 1} onClick={() => setZoom(1)}><Crosshair /></button>
      </aside>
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
