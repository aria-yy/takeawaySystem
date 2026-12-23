import { useMemo, useState } from 'react'
import { Heading } from '@astryxdesign/core/Heading'
import { HStack } from '@astryxdesign/core/HStack'
import { VStack } from '@astryxdesign/core/VStack'
import { TextInput } from '@astryxdesign/core/TextInput'
import { Button } from '@astryxdesign/core/Button'
import { Clock3 } from 'lucide-react'
import {
  addresses, orderLabel, stageClass, type Order, type Place,
} from './scenario'

type Draft = { shop: string; address: string; item: string; due: string }

/**
 * 美团式动态送达时间槽：从当前时间起每 10 分钟一档、覆盖未来 2 小时
 * （北京时区，与后端 due 解析一致）。替代旧的三个固定演示选项。
 */
function dueSlotChoices(): string[] {
  const fmt = new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'Asia/Shanghai',
  })
  const slots: string[] = []
  const start = Math.ceil(Date.now() / 600000) * 600000 + 10 * 60000
  for (let i = 0; i < 12; i++) slots.push(fmt.format(new Date(start + i * 600000)))
  return slots
}

export function PlaceOrder({ orders, shops, busy, onPlace, onMerchant }: {
  orders: Order[]
  shops: Place[]
  busy?: boolean
  onPlace: (draft: {
    shop: string; address: string; item: string; due: string
    point: [number, number]; drop: [number, number]; merchantId?: number
  }) => Promise<Order | undefined> | Order | undefined
  onMerchant: (shop: string) => void
}) {
  const dueSlots = useMemo(() => dueSlotChoices(), [])
  const [draft, setDraft] = useState<Draft>({ shop: '', address: '', item: '', due: dueSlots[2] ?? '' })
  const [error, setError] = useState('')
  const [created, setCreated] = useState<Order>()
  const ready = draft.shop && draft.address && draft.item.trim() && draft.due

  async function submit() {
    if (!ready) {
      setError('请选择商家、送达地址、餐品和要求送达时间')
      return
    }
    const shop = shops.find(item => item.name === draft.shop) ?? shops[0]
    const drop = addresses.find(item => item.name === draft.address) ?? addresses[0]
    if (!shop || !drop) {
      setError('商家或地址不可用')
      return
    }
    setError('')
    try {
      const order = await onPlace({
        shop: draft.shop,
        address: draft.address,
        item: draft.item.trim(),
        due: draft.due,
        point: shop.point,
        drop: drop.point,
        merchantId: shop.id,
      })
      if (order) {
        setCreated(order)
        setDraft({ shop: '', address: '', item: '', due: '' })
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : '下单失败')
    }
  }

  return (
    <main className="panel-page">
      <VStack gap={4} padding={5} className="form-pane">
        <Heading level={1}>下单</Heading>
        <p className="lede">填写商家、餐品和送达要求。订单先到商家，接单后才进入调度。</p>
        {!shops.length && <p className="form-error" role="alert">暂无商家，请先启动 API 或切换仿真模式。</p>}
        <Choice label="商家" options={shops.map(shop => shop.name)} value={draft.shop}
          onChange={shop => setDraft({ ...draft, shop })} />
        <TextInput label="餐品" isRequired placeholder="例如：番茄牛腩饭" value={draft.item}
          onChange={item => setDraft({ ...draft, item })} controlClassName="field" />
        <Choice label="送达地址" options={addresses.map(address => address.name)} value={draft.address}
          onChange={address => setDraft({ ...draft, address })} />
        <Choice label="要求送达" options={dueSlots} value={draft.due}
          onChange={due => setDraft({ ...draft, due })} />
        {error && <p className="form-error" role="alert">{error}</p>}
        <Button label={busy ? '提交中…' : '提交订单'} variant="primary" isDisabled={!!busy || !shops.length}
          onClick={() => { void submit() }} />
        {created && <p className="confirm">#{orderLabel(created)} 已交给{created.shop}。商家接单前不会出现在调度地图。</p>}
        {created && <Button label="去商家接单" onClick={() => onMerchant(created.shop)} />}
      </VStack>
      <VStack gap={3} padding={5} className="detail-pane">
        <Heading level={2}>订单流转</Heading>
        {!orders.length && <p className="lede">还没有订单。</p>}
        {orders.map(order => (
          <article className="flow-row" key={order.id}>
            <HStack align="center" gap={2}>
              <strong>#{orderLabel(order)}</strong>
              <small className={`stage ${stageClass(order.stage)}`}>{order.stage}</small>
              <time><Clock3 size={14} />{order.due} 前</time>
            </HStack>
            <b>{order.item}</b>
            <small>{order.shop} → {order.address}</small>
          </article>
        ))}
      </VStack>
    </main>
  )
}

function Choice({ label, options, value, onChange }: {
  label: string; options: string[]; value: string; onChange: (value: string) => void
}) {
  return (
    <fieldset className="choices">
      <legend>{label}</legend>
      <HStack gap={2} wrap="wrap">
        {options.map(option => (
          <button type="button" key={option} aria-pressed={option === value} onClick={() => onChange(option)}>
            {option}
          </button>
        ))}
      </HStack>
    </fieldset>
  )
}
