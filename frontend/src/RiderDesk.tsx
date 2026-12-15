import { useState } from 'react'
import { Heading } from '@astryxdesign/core/Heading'
import { HStack } from '@astryxdesign/core/HStack'
import { VStack } from '@astryxdesign/core/VStack'
import { Button } from '@astryxdesign/core/Button'
import { riders, type Order } from './scenario'

export function RiderDesk({ orders, onRoute }: {
  orders: Order[]
  onRoute: (order: Order) => void
}) {
  const [name, setName] = useState(riders[0].name)
  const mine = orders.filter(order => order.rider === name && order.stage === '配送中')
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
          {riders.map(rider => {
            const count = orders.filter(order => order.rider === rider.name && order.stage === '配送中').length
            return (
              <button className="queue-row shop-row" key={rider.name} aria-pressed={rider.name === name}
                onClick={() => setName(rider.name)}>
                <HStack align="center" gap={2}>
                  <strong>{rider.name}</strong>
                  <small className={count ? 'stage en-route' : 'stage incoming'}>{count ? '配送中' : '空闲'}</small>
                </HStack>
                <small>{count ? `${count} 笔在手` : '可以接单'}</small>
              </button>
            )
          })}
        </VStack>
      </aside>
      <VStack gap={4} padding={5} className="detail-pane">
        <Heading level={2}>{name}</Heading>
        <p className="lede">示意顺序是每单先取后送，再按下一条要求送达时间。这不是遗传算法排出的路线。</p>
        {stops.map((stop, index) => (
          <article className="task-stop" key={stop.id}>
            <i className={stop.kind === '取' ? 'pickup-mark' : 'dropoff-mark'}>{stop.kind}</i>
            <VStack gap={1}>
              <strong>{index + 1}. {stop.title}</strong>
              <small>#{stop.order.id} · {stop.order.item} · {stop.order.due} 前送达</small>
            </VStack>
          </article>
        ))}
        {!stops.length && <p className="lede">{name}当前没有在手订单。</p>}
        {mine[0] && <Button label="在地图查看第一单" variant="primary" onClick={() => onRoute(mine[0])} />}
      </VStack>
    </main>
  )
}
