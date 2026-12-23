import { useState } from 'react'
import { Heading } from '@astryxdesign/core/Heading'
import { HStack } from '@astryxdesign/core/HStack'
import { VStack } from '@astryxdesign/core/VStack'
import { TextInput } from '@astryxdesign/core/TextInput'
import { Button } from '@astryxdesign/core/Button'
import { orderLabel, stageClass, type Order, type Place } from './scenario'

export function MerchantDesk({ orders, shops, initialShop, busy, onAccept, onPickup, onDispatch }: {
  orders: Order[]
  shops: Place[]
  initialShop: string
  busy?: boolean
  onAccept: (id: number, prep: number) => void
  /** 取餐中订单 → 骑手已到店取餐（美团链路：出餐 → 取餐 → 配送中） */
  onPickup: (id: number) => void
  /** 手动派单：把待派池订单按规则派给最近骑手（自动派单关闭/失败时使用） */
  onDispatch: (mode: string) => void
}) {
  const [shop, setShop] = useState(initialShop || shops[0]?.name || '')
  const mine = orders.filter(order => order.shop === shop)
  const waiting = mine.filter(order => order.stage === '待接单')
  const pendingDispatch = orders.filter(order => order.stage === '待派单')
  const accepted = mine.filter(order => order.stage !== '待接单')

  return (
    <main className="panel-page">
      <aside className="queue">
        <VStack gap={4} padding={5}>
          <Heading level={1}>商家</Heading>
          <p className="lede">选择门店，处理还未接的订单。</p>
        </VStack>
        <VStack className="queue-scroll">
          {!shops.length && <p className="lede">暂无商家。</p>}
          {shops.map(item => {
            const count = orders.filter(order => order.shop === item.name && order.stage === '待接单').length
            return (
              <button className="queue-row shop-row" key={item.name} aria-pressed={item.name === shop}
                onClick={() => setShop(item.name)}>
                <HStack align="center" gap={2}>
                  <strong>{item.name}</strong>
                  {count > 0 && <small className="stage waiting">{count} 待接</small>}
                </HStack>
              </button>
            )
          })}
        </VStack>
      </aside>
      <VStack gap={4} padding={5} className="detail-pane">
        <Heading level={2}>{shop || '请选择门店'}</Heading>
        <p className="lede">预估出餐时间会记在订单上，供之后的调度使用。接单后调度引擎会自动就近派单。</p>
        <Heading level={3}>待接单</Heading>
        {waiting.map(order => <AcceptRow key={order.id} order={order} busy={busy} onAccept={onAccept} />)}
        {!waiting.length && <p className="lede">这家店没有待接订单。</p>}
        {pendingDispatch.length > 0 && (
          <article className="flow-row">
            <HStack align="center" gap={2}>
              <strong>待派单 {pendingDispatch.length} 笔</strong>
              <small className="stage waiting">等待调度引擎指派骑手</small>
            </HStack>
            <b>{pendingDispatch.map(order => `#${orderLabel(order)}`).join('、')}</b>
            <HStack align="end" gap={3} className="accept-row">
              <small className="lede">自动派单未生效？手动触发：</small>
              <Button label={busy ? '派单中…' : '立即派单（就近）'} variant="primary"
                isDisabled={!!busy} onClick={() => onDispatch('rules')} />
            </HStack>
          </article>
        )}
        <Heading level={3}>已接订单</Heading>
        {accepted.map(order => (
          <article className="flow-row" key={order.id}>
            <HStack align="center" gap={2}>
              <strong>#{orderLabel(order)}</strong>
              <small className={`stage ${stageClass(order.stage)}`}>{order.stage}</small>
              <time>{order.due} 前送达</time>
            </HStack>
            <b>{order.item} → {order.address}</b>
            <small>{order.prep ? `预估出餐 ${order.prep} 分钟` : '样例订单，出餐已完成'}</small>
            {order.stage === '取餐中' && (
              <HStack align="end" gap={3} className="accept-row">
                <small className="lede">骑手配送中，到店后点击取餐：</small>
                <Button label={busy ? '处理中…' : '骑手已取餐'} variant="primary"
                  isDisabled={!!busy} onClick={() => onPickup(order.id)} />
              </HStack>
            )}
          </article>
        ))}
        {!accepted.length && <p className="lede">还没有已接订单。</p>}
      </VStack>
    </main>
  )
}

function AcceptRow({ order, busy, onAccept }: {
  order: Order; busy?: boolean; onAccept: (id: number, prep: number) => void
}) {
  const [prep, setPrep] = useState('12')
  const minutes = Number(prep)
  const valid = Number.isInteger(minutes) && minutes >= 1 && minutes <= 60
  return (
    <article className="flow-row">
      <HStack align="center" gap={2}>
        <strong>#{orderLabel(order)}</strong>
        <small className="stage incoming">待接单</small>
        <time>{order.due} 前送达</time>
      </HStack>
      <b>{order.item} → {order.address}</b>
      <HStack align="end" gap={3} className="accept-row">
        <TextInput label="预估出餐（分钟）" inputMode="numeric" value={prep} onChange={setPrep}
          controlClassName="field" width="9rem"
          status={valid ? undefined : { type: 'error', message: '填写 1 到 60 的整数' }} />
        <Button label={busy ? '接单中…' : '接单'} variant="primary" isDisabled={!valid || !!busy}
          onClick={() => onAccept(order.id, minutes)} />
      </HStack>
    </article>
  )
}
