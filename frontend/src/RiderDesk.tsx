import { useState } from 'react'
import { Heading } from '@astryxdesign/core/Heading'
import { HStack } from '@astryxdesign/core/HStack'
import { VStack } from '@astryxdesign/core/VStack'
import { Button } from '@astryxdesign/core/Button'
import { isDeliveringStage, orderLabel, type Order, type Rider } from './scenario'

export function RiderDesk({ orders, riders, onRoute, onPickup }: {
  orders: Order[]
  riders: Rider[]
  onRoute: (order: Order) => void
  /** 骑手确认已到店取餐（取餐中 → 配送中） */
  onPickup: (id: number) => void
}) {
  const [picked, setPicked] = useState(riders[0]?.name ?? '')
  const name = riders.some(rider => rider.name === picked) ? picked : (riders[0]?.name ?? '')
  const mine = orders.filter(order => order.rider === name && isDeliveringStage(order.stage))
    .sort((a, b) => a.due.localeCompare(b.due) || a.id - b.id)
  const stops = mine.flatMap(order => [
    { id: `${order.id}-pick`, kind: '取', title: order.shop, order },
    { id: `${order.id}-drop`, kind: '送', title: order.address, order },
  ])

  return (
    <main className="panel-page">
      <aside className="queue">
        <VStack gap={4} padding={5}>
          <Heading level={1}>骑手</Heading>
          <p className="lede">按在手订单查看下一站。正式取送顺序由调度引擎给出。</p>
        </VStack>
        <VStack className="queue-scroll">
          {!riders.length && <p className="lede">暂无骑手。</p>}
          {riders.map(rider => {
            const count = orders.filter(order => order.rider === rider.name && isDeliveringStage(order.stage)).length
            // 徽标按实际在手单派生：后端状态可能滞后（清单/取消后未回收）
            const offline = rider.status === 'offline'
            const idle = offline || count === 0
            return (
              <button className="queue-row shop-row" key={rider.name} aria-pressed={rider.name === name}
                onClick={() => setPicked(rider.name)}>
                <HStack align="center" gap={2}>
                  <strong>{rider.name}</strong>
                  <small className={idle ? 'stage incoming' : 'stage en-route'}>
                    {offline ? '离线' : idle ? '空闲' : '配送中'}
                  </small>
                </HStack>
                <small>{count ? `${count} 笔在手` : offline ? '已下线' : '可以接单'}</small>
              </button>
            )
          })}
        </VStack>
      </aside>
      <VStack gap={4} padding={5} className="detail-pane">
        <Heading level={2}>{name || '请选择骑手'}</Heading>
        <p className="lede">示意顺序是每单先取后送，再按下一条要求送达时间。这不是遗传算法排出的路线。</p>
        {stops.map((stop, index) => (
          <article className="task-stop" key={stop.id}>
            <i className={stop.kind === '取' ? 'pickup-mark' : 'dropoff-mark'}>{stop.kind}</i>
            <VStack gap={1}>
              <strong>{index + 1}. {stop.title}</strong>
              <small>#{orderLabel(stop.order)} · {stop.order.item} · {stop.order.due} 前送达</small>
            </VStack>
            {stop.kind === '取' && stop.order.stage === '取餐中' && (
              <HStack align="end" gap={2} className="accept-row">
                <Button label="已到店取餐" size="sm" variant="primary"
                  onClick={() => onPickup(stop.order.id)} />
              </HStack>
            )}
          </article>
        ))}
        {!stops.length && <p className="lede">{name ? `${name}当前没有在手订单。` : '暂无在手订单。'}</p>}
        {mine[0] && <Button label="在地图查看第一单" variant="primary" onClick={() => onRoute(mine[0])} />}
      </VStack>
    </main>
  )
}
