import { useCallback, useEffect, useState } from 'react'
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
import { looksLikeGeo } from './geo'
import { DispatchMap } from './DispatchMap'
import { PlaceOrder } from './PlaceOrder'
import { MerchantDesk } from './MerchantDesk'
import { RiderDesk } from './RiderDesk'
import { ExperimentDesk } from './ExperimentDesk'
import { ApiError, apiClient, mapApiOrders, mapApiRider } from './api'
import { computeMetrics, type DispatchMetrics } from './metrics'
import {
  previewGeneticPlaceholder,
  previewGreedy,
  previewRules,
  type StrategyKey,
} from './strategyCompare'
import {
  orderLabel,
  stageClass,
  isDeliveringStage,
  type Order,
  type Place,
  type Rider,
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
const asset = (path: string) => `${import.meta.env.BASE_URL}${path.replace(/^\//, '')}`

function QueueRow({ item, selected, onSelect }: {
  item: Order; selected: boolean; onSelect: () => void
}) {
  return (
    <button className={`queue-row${item.overdue ? ' queue-overdue' : ''}`} onClick={onSelect} aria-pressed={selected}>
      <HStack align="center" gap={2}>
        <strong>#{orderLabel(item)}</strong>
        <small className={`stage ${stageClass(item.stage)}${item.overdue ? ' stage-overdue' : ''}`}>{item.stage}</small>
        <time><Clock3 size={14} />{item.due} 前送达{item.overdue ? ' · 已超时' : ''}</time>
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
      {!orders.length && <p className="lede">暂无订单。</p>}
      {!!orders.length && <Table
        data={orders} idKey="id" hasHover
        columns={[
          { key: 'id', header: '订单号', renderCell: item => <strong>#{orderLabel(item)}</strong> },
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
      />}
    </VStack>
  )
}

export default function App() {
  const [view, setView] = useState<View>('调度地图')
  const [wide, setWide] = useState(false)
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<Filter>('全部')
  const [book, setBook] = useState<Order[]>([])
  const [shopPlaces, setShopPlaces] = useState<Place[]>([])
  const [fleetRiders, setFleetRiders] = useState<Rider[]>([])
  const [selectedId, setSelectedId] = useState<number | undefined>(undefined)
  const [merchantShop, setMerchantShop] = useState('')
  const [ruleNotes, setRuleNotes] = useState<string[]>([])
  const [loadError, setLoadError] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [lastStrategy, setLastStrategy] = useState<StrategyKey | null>(null)
  const [runResults, setRunResults] = useState<Partial<Record<StrategyKey, {
    metrics: DispatchMetrics
    notes: string[]
    source: '实测' | '干跑' | '占位'
  }>>>({})
  const [simApiNote, setSimApiNote] = useState('')

  const dispatchable = book.filter(order => order.stage !== '待接单' && order.stage !== '已送达')
  const matches = dispatchable.filter(order =>
    `#${orderLabel(order)} ${order.shop} ${order.item} ${order.address} ${order.rider ?? ''}`.includes(query.trim()))
  const visible = matches.filter(order =>
    filter === '全部'
    || (filter === '配送中' ? isDeliveringStage(order.stage) : order.stage === filter))
  const active = visible.find(order => order.id === selectedId) ?? visible[0]

  const refreshApi = useCallback(async (silent = false) => {
    if (!silent) setLoading(true)
    try {
      const [orders, merchants, riders, simState] = await Promise.all([
        apiClient.listOrders(),
        apiClient.listMerchants(),
        apiClient.listRiders(),
        apiClient.getSimulationState().catch(() => null),
      ])
      // 切换到仿真后，忽略仍在飞行中的 API 响应，避免覆盖本地样例。
      const mapped = mapApiOrders(orders)
      setBook(mapped)
      setShopPlaces(merchants.map(merchant => ({
        id: merchant.id,
        name: merchant.name,
        point: [merchant.lng ?? 500, merchant.lat ?? 400] as [number, number],
      })))
      setFleetRiders(riders.map(mapApiRider))
      setLoadError('')
      // Stream C `/api/simulation/status`：种子 + 福田包围盒；未就绪则静默
      setSimApiNote(simState
        ? [
            `仿真种子 ${simState.seed ?? '—'}`,
            simState.map ? `福田 bbox ${simState.map.min_lng}~${simState.map.max_lng}°E` : null,
            simState.order_count != null ? `${simState.order_count} 单` : null,
          ].filter(Boolean).join(' · ')
        : '')
      setSelectedId(current => {
        if (current && mapped.some(order => order.id === current)) return current
        return mapped.find(order => order.stage !== '待接单')?.id ?? mapped[0]?.id
      })
      setMerchantShop(current => {
        if (merchants.some(item => item.name === current)) return current
        return merchants[0]?.name ?? current
      })
    } catch (error) {
      const message = error instanceof ApiError
        ? error.detail
        : '无法连接 API。请确认 Docker Compose 已启动，或切换到仿真模式。'
      setLoadError(message)
      if (!silent) setBook([])
    } finally {
    }
  }, [])

  useEffect(() => {
    void refreshApi()
    const timer = window.setInterval(() => { void refreshApi(true) }, 5000)
    return () => window.clearInterval(timer)
  }, [refreshApi])

  useEffect(() => {
    function escape(event: KeyboardEvent) {
      if (event.key === 'Escape') setWide(false)
    }
    window.addEventListener('keydown', escape)
    return () => window.removeEventListener('keydown', escape)
  }, [])

  function showRoute(item: Order, options?: { keepWide?: boolean }) {
    setQuery('')
    setFilter('全部')
    setSelectedId(item.id)
    setView('调度地图')
    // 大屏内点其它骑手应停留在大屏；从订单/骑手页进入则退出大屏
    if (!options?.keepWide) setWide(false)
  }

  async function handlePlace(draft: {
    shop: string; address: string; item: string; due: string
    point: [number, number]; drop: [number, number]; merchantId?: number
  }) {
    setBusy(true)
    try {
      // API 模式必须提交 GCJ-02 经纬度：PlaceOrder 的送达点列表来自本地样例
      // （旧网格像素坐标），非地理坐标时按门店位置生成确定性偏移的送达点。
      const geoDrop = looksLikeGeo([draft.drop])
        ? draft.drop
        : (() => {
            const seed = draft.address.split('').reduce((acc, ch) => acc + ch.charCodeAt(0), 0)
            const jitter = (i: number) => ((seed * (i + 3)) % 7) * 0.0008
            return [
              draft.point[0] + 0.004 + jitter(0),
              draft.point[1] + 0.003 + jitter(1),
            ] as [number, number]
          })()
      const [hour, minute] = draft.due.split(':').map(Number)
      // 与 mapper / 后端展示一致：按 Asia/Shanghai 墙钟写入送达要求。
      const day = new Intl.DateTimeFormat('en-CA', {
        timeZone: 'Asia/Shanghai',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
      }).format(new Date())
      const hh = String(Number.isFinite(hour) ? hour : 13).padStart(2, '0')
      const mm = String(Number.isFinite(minute) ? minute : 0).padStart(2, '0')
      let dueAt = new Date(`${day}T${hh}:${mm}:00+08:00`)
      // 时间槽可能跨午夜（如 23:50 下单选 00:10）：拼出的时刻早于当前则加一天
      if (dueAt.getTime() < Date.now() - 300000) {
        dueAt = new Date(dueAt.getTime() + 86400000)
      }
      const created = await apiClient.createOrder({
        merchant_id: draft.merchantId,
        items_summary: draft.item,
        pickup_address: draft.shop,
        dropoff_address: draft.address,
        required_delivery_at: dueAt.toISOString(),
        pickup_lng: draft.point[0],
        pickup_lat: draft.point[1],
        dropoff_lng: geoDrop[0],
        dropoff_lat: geoDrop[1],
        route_points: [draft.point, geoDrop],
      })
      await refreshApi(true)
      return mapApiOrders([created])[0]
    } finally {
      setBusy(false)
    }
  }

  async function handleAccept(id: number, prep: number) {
    setBusy(true)
    try {
      await apiClient.acceptOrder(id, prep)
      await refreshApi(true)
    } catch (error) {
      setLoadError(error instanceof ApiError ? error.detail : '接单失败')
    } finally {
      setBusy(false)
    }
  }

  async function handlePickup(id: number) {
    setBusy(true)
    try {
      await apiClient.pickupOrder(id)
      await refreshApi(true)
    } catch (error) {
      setLoadError(error instanceof ApiError ? error.detail : '取餐状态更新失败')
    } finally {
      setBusy(false)
    }
  }

  function rememberRun(
    strategy: StrategyKey,
    orders: Order[],
    notes: string[],
    source: '实测' | '干跑' | '占位' = '实测',
    /** 派单会改待派池：丢掉其它策略的旧对比结果，避免实验卡显示过期干跑 */
    replaceOthers = false,
  ) {
    const entry = { metrics: computeMetrics(orders), notes, source }
    setRunResults(current => (replaceOthers
      ? { [strategy]: entry }
      : { ...current, [strategy]: entry }))
  }

  async function handleAssign(strategy: StrategyKey) {
    setLastStrategy(strategy)
    setBusy(true)
    try {
      const result = await apiClient.runDispatch(strategy)
      const notes = result.notes.length ? result.notes : [result.message]
      setRuleNotes(notes)
      await refreshApi(true)
      const ordersNow = await apiClient.listOrders().then(mapApiOrders).catch(() => book)
      const returned = (result.strategy || strategy).toLowerCase()
      const isGaPlaceholder = (returned === 'ga' || returned === 'genetic' || strategy === 'genetic')
        && result.assigned === 0
      rememberRun(
        strategy,
        ordersNow,
        notes,
        isGaPlaceholder ? '占位' : '实测',
        !isGaPlaceholder,
      )
    } catch (error) {
      setRuleNotes([error instanceof ApiError ? error.detail : '派单失败'])
    } finally {
      setBusy(false)
    }
  }

  async function handleCompare() {
    setBusy(true)
    try {
      const remote = await apiClient.compareDispatch()
      if (remote?.strategies?.length) {
        const next: Partial<Record<StrategyKey, {
          metrics: DispatchMetrics
          notes: string[]
          source: '实测' | '干跑' | '占位'
        }>> = {}
        for (const row of remote.strategies) {
          const key = (row.strategy === 'rules' || row.strategy === 'rule'
            ? 'rules_fallback'
            : row.strategy === 'ga' ? 'genetic' : row.strategy) as StrategyKey
          if (key !== 'greedy' && key !== 'rules_fallback' && key !== 'genetic') continue
          next[key] = {
            notes: row.notes ?? [],
            source: '实测',
            metrics: {
              orderCount: book.length,
              pendingAccept: book.filter(o => o.stage === '待接单').length,
              pendingDispatch: book.filter(o => o.stage === '待派单').length,
              delivering: book.filter(o => isDeliveringStage(o.stage)).length,
              lateCount: row.late_count ?? 0,
              overtimeRate: row.overtime_rate ?? null,
              totalKm: row.total_distance_km ?? computeMetrics(book).totalKm,
              totalEtaMinutes: row.total_duration_minutes ?? null,
            },
          }
        }
        setRunResults(next)
        setRuleNotes(['已使用 POST /api/dispatch/compare 回填指标。'])
        return
      }
      // TODO: 后端 compare 未就绪时，前端干跑 greedy/rules；genetic 占位
      const greedy = previewGreedy(book, fleetRiders)
      const rules = previewRules(book, fleetRiders)
      const genetic = previewGeneticPlaceholder(book)
      setRunResults({
        greedy: { metrics: greedy.metrics, notes: greedy.notes, source: '干跑' },
        rules_fallback: { metrics: rules.metrics, notes: rules.notes, source: '干跑' },
        genetic: { metrics: genetic.metrics, notes: genetic.notes, source: '占位' },
      })
      setRuleNotes([
        '后端暂无 /api/dispatch/compare，已用前端干跑填充 greedy/rules；遗传请点「执行遗传」走 API。',
        ...greedy.notes.slice(0, 1),
        ...rules.notes.slice(0, 1),
      ])
    } catch (error) {
      setRuleNotes([error instanceof ApiError ? error.detail : '策略对比失败'])
    } finally {
      setBusy(false)
    }
  }

  return (
    <Theme theme={themes[defaultThemeSlug]} mode="light">
      <VStack className={`workspace${wide ? ' wide' : ''}`}>
        <header className="topbar">
          <strong className="logo"><img src={asset('favicon.svg')} alt="" />Takeaway</strong>
          {!wide && <nav aria-label="工作区">
            {views.map(({ name, icon: Icon }) => (
              <button key={name} onClick={() => { setWide(false); setView(name) }}
                aria-current={name === view ? 'page' : undefined}><Icon size={18} />{name}</button>
            ))}
          </nav>}
          <HStack gap={4} align="center" className="tools">
            <small className="sim">
              {simApiNote || '对接 FastAPI'}
            </small>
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
        {loadError && (
          <HStack className="banner error" gap={3} align="center" padding={4}>
            <p role="alert">{loadError}</p>
            <Button label="重试" onClick={() => { void refreshApi() }} />
          </HStack>
        )}
        {loading && !loadError && (
          <p className="banner">正在从 API 加载订单…</p>
        )}
        {view === '订单' && <OrderDirectory orders={book} onSelect={showRoute} />}
        {view === '下单' && <PlaceOrder
          orders={book}
          shops={shopPlaces}
          busy={busy}
          onPlace={handlePlace}
          onMerchant={shop => { setMerchantShop(shop); setView('商家') }}
        />}
        {view === '商家' && <MerchantDesk key={merchantShop} orders={book} shops={shopPlaces}
          initialShop={merchantShop} busy={busy}
          onAccept={(id, prep) => { void handleAccept(id, prep) }}
          onDispatch={(mode) => { void handleAssign(mode as StrategyKey) }} />}
        {view === '骑手' && (<RiderDesk orders={book} riders={fleetRiders} onRoute={showRoute}
          onPickup={(id) => { void handlePickup(id) }} />)}
        {view === '实验' && <ExperimentDesk
          orders={book}
          riders={fleetRiders}
          notes={ruleNotes}
          busy={busy}
          lastStrategy={lastStrategy}
          runResults={runResults}
          onAssign={strategy => { void handleAssign(strategy) }}
          onCompare={() => { void handleCompare() }}
        />}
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
          {active ? <DispatchMap
            key={active.id}
            order={active}
            fleet={book}
            riders={fleetRiders}
            places={shopPlaces}
            onSelect={item => showRoute(item, { keepWide: wide })}
            wide={wide}
            showMetrics={wide}
          /> :
            <VStack className="empty-map" align="center" justify="center" gap={3}>
              <Heading level={3}>{loading ? '加载中…' : '暂无配送路线'}</Heading>
              {!loading && <Button label="清除筛选" onClick={() => { setQuery(''); setFilter('全部') }} />}
            </VStack>}
        </main>}
      </VStack>
    </Theme>
  )
}
