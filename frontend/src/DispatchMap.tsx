import { useEffect, useState } from 'react'
import { HStack } from '@astryxdesign/core/HStack'
import { Button } from '@astryxdesign/core/Button'
import {
  Check, Crosshair, House, MapPin, Minus, Moped, Navigation, Pause, Play, Plus, Store,
} from 'lucide-react'
import { orderLabel, pointAlong, type Order, type Point } from './scenario'

const places = [
  ['江湾大学', 297, 99], ['科技园', 672, 91], ['南湖公园', 771, 150],
  ['长宁路', 245, 192, 5], ['文教路', 378, 246, -78], ['翠苑小区', 91, 301],
  ['中央公园', 455, 274], ['中山路', 624, 319, -13], ['东华广场', 701, 368],
  ['滨江路', 424, 519, -8], ['江 湾 河', 586, 440], ['春晓公园', 463, 578],
  ['科创大厦', 884, 161], ['文化中心', 143, 620], ['文心路', 190, 561, -10],
  ['长青里', 775, 652], ['环城高架', 582, 669, 25], ['南岸路', 637, 560, 60],
  ['望江路', 819, 349, -80], ['医院', 938, 351], ['湖滨路', 509, 217, 5],
] as const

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
      <section><small>配送距离</small><strong>{order.km} km</strong></section>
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

export function DispatchMap({ order, fleet, onSelect }: {
  order: Order; fleet: Order[]; onSelect: (order: Order) => void
}) {
  const [zoom, setZoom] = useState(1)
  const [progress, setProgress] = useState(order.progress)
  const [playback, setPlayback] = useState<Playback>('idle')
  const [offset, setOffset] = useState(0)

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

  const position = pointAlong(order.route, progress)
  const focus = order.rider || playback !== 'idle' ? position : pointAlong(order.route, 0.5)
  const direction = pointAlong(order.route, Math.min(1, progress + 0.01))
  const heading = Math.atan2(direction[1] - position[1], direction[0] - position[0])
  return (
    <section className="map" aria-label={`订单 ${order.id} 配送地图：${order.shop} 至 ${order.address}`}>
      <section className="atlas" style={{
        width: `${zoom * 100}%`, height: `${zoom * 100}%`,
        left: `${(1 - zoom) * focus[0] / 10}%`, top: `${(1 - zoom) * focus[1] / 8}%`,
      }}>
        {places.map(([label, x, y, angle]) => (
          <small className="place" key={label} style={{ ...at([x, y]), rotate: `${angle ?? 0}deg` }}>
            {label}
          </small>
        ))}
        <svg viewBox="0 0 1000 800" preserveAspectRatio="none" aria-hidden="true">
          <g strokeLinejoin="round" strokeLinecap="round" fill="none">
            <polyline points={order.route.join(' ')} stroke="white" strokeWidth="12" />
            <polyline points={order.route.join(' ')} stroke="currentColor" strokeWidth="7" />
            <polyline points={order.route.join(' ')} pathLength="100" stroke="white" strokeWidth="2.5"
              strokeDasharray=".7 4.3" />
          </g>
        </svg>
        {playback === 'idle' && fleet.filter(item => item.rider && item.id !== order.id).map(item => (
          <button type="button" key={item.id} className="other-rider"
            aria-label={`查看${item.rider}的配送路线`} style={at(pointAlong(item.route, item.progress))}
            onClick={() => onSelect(item)}><Moped size={20} /></button>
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
        <strong><MapPin size={17} />江湾区</strong>
        <small><Store size={16} />取餐点</small>
        <small><House size={16} />送达点</small>
        <small><Moped size={18} />骑手</small>
      </header>
      <aside className="zoom">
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
