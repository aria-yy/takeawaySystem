import { useEffect, useState } from 'react'
import { Theme } from '@astryxdesign/core/theme'
import { Heading } from '@astryxdesign/core/Heading'
import { HStack } from '@astryxdesign/core/HStack'
import { VStack } from '@astryxdesign/core/VStack'
import { TextInput } from '@astryxdesign/core/TextInput'
import { Table } from '@astryxdesign/core/Table'
import { Button } from '@astryxdesign/core/Button'
import {
  ChevronRight, ClipboardList, Clock3, Map, Maximize, Minimize, Moped, Users,
} from 'lucide-react'
import { themes, defaultThemeSlug } from './astryx-themes'
import { DispatchMap } from './DispatchMap'
import { orders, type Order } from './scenario'

const views = [
  { name: '调度地图', icon: Map },
  { name: '订单列表', icon: ClipboardList },
  { name: '骑手列表', icon: Users },
] as const
type View = typeof views[number]['name']
const filters = ['全部', '配送中', '待派单'] as const
type Filter = typeof filters[number]

function status(item: Order) {
  return item.rider ? '配送中' : '待派单'
}

function QueueRow({ item, selected, onSelect }: {
  item: Order; selected: boolean; onSelect: () => void
}) {
  return (
    <button className="queue-row" onClick={onSelect} aria-pressed={selected}>
      <HStack align="center" gap={2}>
        <strong>#{item.id}</strong>
        <small className={item.rider ? 'en-route' : 'waiting'}>{status(item)}</small>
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

function Directory({ view, onSelect }: { view: View; onSelect: (item: Order) => void }) {
  const riders = view === '骑手列表'
  return (
    <VStack gap={5} padding={6} className="directory">
      <Heading level={1}>{view}</Heading>
      <Table
        data={riders ? orders.filter(o => o.rider) : orders}
        idKey="id" hasHover
        columns={[
          { key: 'id', header: riders ? '配送骑手' : '订单号',
            renderCell: item => <strong>{riders ? item.rider : `#${item.id}`}</strong> },
          { key: 'shop', header: '取餐点' }, { key: 'address', header: '送达点' },
          { key: 'rider', header: riders ? '在手订单' : '配送骑手',
            renderCell: item => riders ? `#${item.id}` : item.rider ?? '待派单' },
          { key: 'due', header: '要求送达' },
          { key: 'eta', header: '预计送达', renderCell: item => item.eta ?? '—' },
          { key: 'route', header: '操作', renderCell: item =>
            <Button label="查看路线" onClick={() => onSelect(item)} /> },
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
  const [selected, setSelected] = useState(orders[0])
  const matches = orders.filter(o =>
    `#${o.id} ${o.shop} ${o.address} ${o.rider ?? ''}`.includes(query.trim()))
  const visible = matches.filter(o => filter === '全部' || status(o) === filter)
  const active = visible.includes(selected) ? selected : visible[0]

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
    setSelected(item)
    setView('调度地图')
  }

  return (
    <Theme theme={themes[defaultThemeSlug]} mode="light">
      <VStack className={`workspace${wide ? ' wide' : ''}`}>
        <header className="topbar">
          <strong className="logo"><img src="/favicon.svg" alt="" />Takeaway</strong>
          {!wide && <nav aria-label="工作区">
            {views.map(({ name, icon: Icon }) => (
              <button key={name} onClick={() => setView(name)}
                aria-current={name === view ? 'page' : undefined}><Icon size={18} />{name}</button>
            ))}
          </nav>}
          <HStack gap={4} align="center" className="tools">
            <small className="sim">仿真模式</small>
            <Button label={wide ? '退出大屏' : '调度大屏'} variant="primary"
              icon={wide ? <Minimize size={16} /> : <Maximize size={16} />}
              onClick={() => { showRoute(active ?? selected); setWide(!wide) }} />
          </HStack>
        </header>
        {view !== '调度地图' ? <Directory view={view} onSelect={showRoute} /> :
          <main className="dispatch">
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
                      {name} {name === '全部' ? matches.length : matches.filter(o => status(o) === name).length}
                    </button>
                  ))}
                </HStack>
              </VStack>
              <VStack className="queue-scroll" key={filter + query}>
                {visible.map(item =>
                  <QueueRow key={item.id} item={item} selected={item === active}
                    onSelect={() => setSelected(item)} />
                )}
                {!active && <p>没有匹配的订单</p>}
              </VStack>
            </aside>}
            {active ? <DispatchMap key={active.id} order={active} onSelect={showRoute} /> :
              <VStack className="empty-map" align="center" justify="center" gap={3}>
                <Heading level={3}>暂无配送路线</Heading>
                <Button label="清除筛选" onClick={() => showRoute(selected)} />
              </VStack>}
          </main>}
      </VStack>
    </Theme>
  )
}
