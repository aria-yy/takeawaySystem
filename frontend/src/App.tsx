import { useEffect, useState } from 'react'
import { Theme } from '@astryxdesign/core/theme'
import { Heading } from '@astryxdesign/core/Heading'
import { HStack } from '@astryxdesign/core/HStack'
import { VStack } from '@astryxdesign/core/VStack'
import { TextInput } from '@astryxdesign/core/TextInput'
import { Table } from '@astryxdesign/core/Table'
import { Button } from '@astryxdesign/core/Button'
import {
  ChevronRight, ClipboardList, Clock3, Map, Maximize, Minimize, Moped, Plus, Scale, Store,
} from 'lucide-react'
import { themes, defaultThemeSlug } from './astryx-themes'
import { DispatchMap } from './DispatchMap'
import { PlaceOrder } from './PlaceOrder'
import { MerchantDesk } from './MerchantDesk'
import { RiderDesk } from './RiderDesk'
import { ExperimentDesk } from './ExperimentDesk'
import {
  assignByRules, orders as seedOrders, shops, stageClass, type Order,
} from './scenario'

const views = [
  { name: '调度地图', icon: Map },
  { name: '订单', icon: ClipboardList },
  { name: '下单', icon: Plus },
  { name: '商家', icon: Store },
  { name: '骑手', icon: Moped },
  { name: '实验', icon: Scale },
] as const
type View = typeof views[number]['name']
const filters = ['全部', '配送中', '待派单'] as const
type Filter = typeof filters[number]

function QueueRow({ item, selected, onSelect }: {
  item: Order; selected: boolean; onSelect: () => void
}) {
  return (
    <button className="queue-row" onClick={onSelect} aria-pressed={selected}>
      <HStack align="center" gap={2}>
        <strong>#{item.id}</strong>
        <small className={`stage ${stageClass(item.stage)}`}>{item.stage}</small>
        <time><Clock3 size={14} />{item.due} 前送达</time>
      </HStack>
      <VStack gap={2} className="stops">
        <b>{item.shop}</b>
        <b>{item.address}</b>
      </VStack>
      <HStack align="center" gap={2} className="assignment">
        <Moped size={17} />{item.rider ?? '等待分配'}<i />{item.km} km<ChevronRight size={16} />
      </HStack>
    </button>
  )
}

function OrderDirectory({ orders, onSelect }: { orders: Order[]; onSelect: (item: Order) => void }) {
  return (
    <VStack gap={5} padding={6} className="directory">
      <Heading level={1}>订单</Heading>
      <p className="lede">从下单到配送的当前快照。待接单还在商家，不能查看配送路线。</p>
      <Table
        data={orders} idKey="id" hasHover
        columns={[
          { key: 'id', header: '订单号', renderCell: item => <strong>#{item.id}</strong> },
          { key: 'item', header: '餐品' },
          { key: 'shop', header: '商家' },
          { key: 'address', header: '送达点' },
          { key: 'stage', header: '状态', renderCell: item =>
            <small className={`stage ${stageClass(item.stage)}`}>{item.stage}</small> },
          { key: 'rider', header: '骑手', renderCell: item => item.rider ?? '—' },
          { key: 'due', header: '要求送达' },
          { key: 'route', header: '操作', renderCell: item => item.stage === '待接单'
            ? <Button label="待商家接单" isDisabled />
            : <Button label="查看路线" onClick={() => onSelect(item)} /> },
        ]}
      />
    </VStack>
  )
}

export default function App() {
  const [view, setView] = useState<View>('调度地图')
  const [wide, setWide] = useState(false)
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<Filter>('全部')
  const [book, setBook] = useState(seedOrders)
  const [selectedId, setSelectedId] = useState(seedOrders[0].id)
  const [merchantShop, setMerchantShop] = useState(shops[0].name)
  const [ruleNotes, setRuleNotes] = useState<string[]>([])
  const dispatchable = book.filter(order => order.stage !== '待接单')
  const matches = dispatchable.filter(order =>
    `#${order.id} ${order.shop} ${order.item} ${order.address} ${order.rider ?? ''}`.includes(query.trim()))
  const visible = matches.filter(order => filter === '全部' || order.stage === filter)
  const active = visible.find(order => order.id === selectedId) ?? visible[0]

  useEffect(() => {
    function escape(event: KeyboardEvent) {
      if (event.key === 'Escape') setWide(false)
    }
    window.addEventListener('keydown', escape)
    return () => window.removeEventListener('keydown', escape)
  }, [])

  function showRoute(item: Order) {
    setQuery('')
    setFilter('全部')
    setSelectedId(item.id)
    setView('调度地图')
    setWide(false)
  }

  return (
    <Theme theme={themes[defaultThemeSlug]} mode="light">
      <VStack className={`workspace${wide ? ' wide' : ''}`}>
        <header className="topbar">
          <strong className="logo"><img src="/favicon.svg" alt="" />Takeaway</strong>
          {!wide && <nav aria-label="工作区">
            {views.map(({ name, icon: Icon }) => (
              <button key={name} onClick={() => { setWide(false); setView(name) }}
                aria-current={name === view ? 'page' : undefined}><Icon size={18} />{name}</button>
            ))}
          </nav>}
          <HStack gap={4} align="center" className="tools">
            <small className="sim">仿真模式</small>
            <Button label={wide ? '退出大屏' : '调度大屏'} variant="primary"
              icon={wide ? <Minimize size={16} /> : <Maximize size={16} />}
              onClick={() => {
                if (active) setSelectedId(active.id)
                setQuery('')
                setFilter('全部')
                setView('调度地图')
                setWide(!wide)
              }} />
          </HStack>
        </header>
        {view === '订单' && <OrderDirectory orders={book} onSelect={showRoute} />}
        {view === '下单' && <PlaceOrder orders={book} onPlace={order => setBook([order, ...book])}
          onMerchant={shop => { setMerchantShop(shop); setView('商家') }} />}
        {view === '商家' && <MerchantDesk key={merchantShop} orders={book} initialShop={merchantShop}
          onAccept={(id, prep) => setBook(book.map(order =>
            order.id === id ? { ...order, stage: '待派单', prep } : order))} />}
        {view === '骑手' && <RiderDesk orders={book} onRoute={showRoute} />}
        {view === '实验' && <ExperimentDesk orders={book} notes={ruleNotes} onAssign={() => {
          const result = assignByRules(book)
          setBook(result.orders)
          setRuleNotes(result.notes)
        }} />}
        {view === '调度地图' && <main className="dispatch">
          {!wide && <aside className="queue">
            <VStack gap={4} padding={5}>
              <HStack align="center" gap={2}>
                <Heading level={1}>配送订单</Heading>
                <strong className="count">{matches.length}</strong>
              </HStack>
              <TextInput label="搜索订单" isLabelHidden hasClear startIcon="search"
                placeholder="搜索订单号、商家、地址或骑手" value={query} onChange={setQuery}
                controlClassName="search" />
              <HStack className="filters" gap={1} padding={1}>
                {filters.map(name => (
                  <button key={name} aria-pressed={filter === name} onClick={() => setFilter(name)}>
                    {name} {name === '全部' ? matches.length : matches.filter(order => order.stage === name).length}
                  </button>
                ))}
              </HStack>
            </VStack>
            <VStack className="queue-scroll" key={filter + query}>
              {visible.map(item =>
                <QueueRow key={item.id} item={item} selected={item === active}
                  onSelect={() => setSelectedId(item.id)} />
              )}
              {!active && <p>没有匹配的订单</p>}
            </VStack>
          </aside>}
          {active ? <DispatchMap key={active.id} order={active} fleet={book} onSelect={showRoute} /> :
            <VStack className="empty-map" align="center" justify="center" gap={3}>
              <Heading level={3}>暂无配送路线</Heading>
              <Button label="清除筛选" onClick={() => { setQuery(''); setFilter('全部') }} />
            </VStack>}
        </main>}
      </VStack>
    </Theme>
  )
}
