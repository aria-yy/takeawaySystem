import { useState } from 'react'
import { Heading } from '@astryxdesign/core/Heading'
import { HStack } from '@astryxdesign/core/HStack'
import { VStack } from '@astryxdesign/core/VStack'
import { TextInput } from '@astryxdesign/core/TextInput'
import { Button } from '@astryxdesign/core/Button'
import { Clock3 } from 'lucide-react'
import {
  addresses, createOrder, dueChoices, shops, stageClass, type Order,
} from './scenario'

type Draft = { shop: string; address: string; item: string; due: string }

export function PlaceOrder({ orders, onPlace, onMerchant }: {
  orders: Order[]
  onPlace: (order: Order) => void
  onMerchant: (shop: string) => void
}) {
  const [draft, setDraft] = useState<Draft>({ shop: '', address: '', item: '', due: '' })
  const [error, setError] = useState('')
  const [created, setCreated] = useState<Order>()
  const ready = draft.shop && draft.address && draft.item.trim() && draft.due

  function submit() {
    if (!ready) {
      setError('请选择商家、送达地址、餐品和要求送达时间')
      return
    }
    const order = createOrder({
      id: Math.max(...orders.map(item => item.id)) + 1,
      shop: draft.shop, address: draft.address, item: draft.item.trim(), due: draft.due,
    })
    onPlace(order)
    setCreated(order)
    setError('')
    setDraft({ shop: '', address: '', item: '', due: '' })
  }

  return (
    <main className="panel-page">
      <VStack gap={4} padding={5} className="form-pane">
        <Heading level={1}>下单</Heading>
        <p className="lede">填写商家、餐品和送达要求。订单先到商家，接单后才进入调度。</p>
        <Choice label="商家" options={shops.map(shop => shop.name)} value={draft.shop}
          onChange={shop => setDraft({ ...draft, shop })} />
        <TextInput label="餐品" isRequired placeholder="例如：番茄牛腩饭" value={draft.item}
          onChange={item => setDraft({ ...draft, item })} controlClassName="field" />
        <Choice label="送达地址" options={addresses.map(address => address.name)} value={draft.address}
          onChange={address => setDraft({ ...draft, address })} />
        <Choice label="要求送达" options={dueChoices} value={draft.due}
          onChange={due => setDraft({ ...draft, due })} />
        {error && <p className="form-error" role="alert">{error}</p>}
        <Button label="提交订单" variant="primary" onClick={submit} />
        {created && <p className="confirm">#{created.id} 已交给{created.shop}。商家接单前不会出现在调度地图。</p>}
        {created && <Button label="去商家接单" onClick={() => onMerchant(created.shop)} />}
      </VStack>
      <VStack gap={3} padding={5} className="detail-pane">
        <Heading level={2}>订单流转</Heading>
        {orders.map(order => (
          <article className="flow-row" key={order.id}>
            <HStack align="center" gap={2}>
              <strong>#{order.id}</strong>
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
