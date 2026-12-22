import { useCallback, useEffect, useRef, useState } from 'react'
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
import { ExperimentDesk, type StrategyRunResult } from './ExperimentDesk'
import { ApiError, apiClient, mapApiOrders, mapApiRider } from './api'
import { withAtlasRoute } from './atlas'
import { computeMetrics } from './metrics'
import { modeName } from './ruleCopy'
import {
  previewAllStrategies,
  previewGeneticPlaceholder,
  previewGreedy,
  previewRules,
  type StrategyKey,
} from './strategyCompare'
import {
  orderLabel,
  orders as seedOrders,
  riders as seedRiders,
  shops as seedShops,
  stageClass,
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
type DataMode = 'api' | 'sim'

const MODE_KEY = 'takeaway-data-mode'
const asset = (path: string) => `${import.meta.env.BASE_URL}${path.replace(/^\//, '')}`

function readMode(): DataMode {
  try {
    return localStorage.getItem(MODE_KEY) === 'sim' ? 'sim' : 'api'
  } catch {
    return 'api'
  }
}

function QueueRow({ item, selected, onSelect }: {
  item: Order; selected: boolean; onSelect: () => void
}) {
  return (
    <button className="queue-row" onClick={onSelect} aria-pressed={selected}>
      <HStack align="center" gap={2}>
        <strong>#{orderLabel(item)}</strong>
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
  const [mode, setMode] = useState<DataMode>(readMode)
  const [book, setBook] = useState<Order[]>(mode === 'sim' ? seedOrders.map(withAtlasRoute) : [])
  const [shopPlaces, setShopPlaces] = useState<Place[]>(seedShops)
  const [fleetRiders, setFleetRiders] = useState<Rider[]>(seedRiders)
  const [selectedId, setSelectedId] = useState<number | undefined>(seedOrders[0]?.id)
  const [merchantShop, setMerchantShop] = useState(seedShops[0].name)
  const [ruleNotes, setRuleNotes] = useState<string[]>([])
  const [loadError, setLoadError] = useState('')
  const [loading, setLoading] = useState(mode === 'api')
  const [busy, setBusy] = useState(false)
  const [lastStrategy, setLastStrategy] = useState<StrategyKey | null>(null)
  const [appliedName, setAppliedName] = useState<string | null>(null)
  const [runResults, setRunResults] = useState<Partial<Record<StrategyKey, StrategyRunResult>>>({})
  const [simApiNote, setSimApiNote] = useState('')
  const modeRef = useRef(mode)
  modeRef.current = mode

  const dispatchable = book.filter(order => order.stage !== '待接单')
  const matches = dispatchable.filter(order =>
    `#${orderLabel(order)} ${order.shop} ${order.item} ${order.address} ${order.rider ?? ''}`.includes(query.trim()))
  const visible = matches.filter(order => filter === '全部' || order.stage === filter)
  const active = visible.find(order => order.id === selectedId) ?? visible[0]

  const refreshApi = useCallback(async (silent = false) => {
    if (!silent) setLoading(true)
    try {
      const [orders, merchants, riders, simState, dispatchState] = await Promise.all([
        apiClient.listOrders(),
        apiClient.listMerchants(),
        apiClient.listRiders(),
        apiClient.getSimulationState().catch(() => null),
        apiClient.dispatchStatus().catch(() => null),
      ])
      // 切换到仿真后，忽略仍在飞行中的 API 响应，避免覆盖本地样例。
      if (modeRef.current !== 'api') return
      const mapped = mapApiOrders(orders).map(withAtlasRoute)
      setBook(mapped)
      if (dispatchState?.last_applied_name) setAppliedName(dispatchState.last_applied_name)
      setShopPlaces(merchants.map(merchant => ({
        id: merchant.id,
        name: merchant.name,
        point: [merchant.grid_x ?? 500, merchant.grid_y ?? 400] as [number, number],
      })))
      setFleetRiders(riders.map(mapApiRider))
      setLoadError('')
      // Stream C `/api/simulation/status`：种子 + 网格；未就绪则静默
      setSimApiNote(simState
        ? [
            `仿真种子 ${simState.seed ?? '—'}`,
            `${simState.width}×${simState.height}`,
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
      if (modeRef.current !== 'api') return
      const message = error instanceof ApiError
        ? error.detail
        : '无法连接 API。请确认 Docker Compose 已启动，或切换到仿真模式。'
      setLoadError(message)
      if (!silent) setBook([])
    } finally {
      if (modeRef.current === 'api' && !silent) setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (mode !== 'api') return
    void refreshApi()
    const timer = window.setInterval(() => { void refreshApi(true) }, 5000)
    return () => window.clearInterval(timer)
  }, [mode, refreshApi])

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

  function applySimSnapshot() {
    const demo = seedOrders.map(withAtlasRoute)
    setBook(demo)
    setShopPlaces(seedShops)
    setFleetRiders(seedRiders)
    setSelectedId(demo[0]?.id)
    setMerchantShop(seedShops[0].name)
    setLoadError('')
    setLoading(false)
    setRuleNotes([])
    setRunResults({})
    setAppliedName(null)
    setSimApiNote('')
  }

  function switchMode(next: DataMode) {
    if (next === mode) return
    try {
      localStorage.setItem(MODE_KEY, next)
    } catch {
      /* ignore */
    }
    setMode(next)
    setRuleNotes([])
    setRunResults({})
    setAppliedName(null)
    if (next === 'sim') applySimSnapshot()
  }

  async function handlePlace(draft: {
    shop: string; address: string; item: string; due: string
    point: [number, number]; drop: [number, number]; merchantId?: number
  }) {
    if (mode === 'sim') {
      const nextId = Math.max(0, ...book.map(item => item.id)) + 1
      const order: Order = {
        id: nextId,
        orderNo: String(nextId),
        shop: draft.shop,
        item: draft.item,
        address: draft.address,
        due: draft.due,
        stage: '待接单',
        progress: 0,
        route: [draft.point, draft.drop],
        km: Math.round(Math.hypot(draft.drop[0] - draft.point[0], draft.drop[1] - draft.point[1]) / 90) / 10,
      }
      setBook([withAtlasRoute(order), ...book])
      return order
    }
    setBusy(true)
    try {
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
      const dueAt = new Date(`${day}T${hh}:${mm}:00+08:00`)
      const created = await apiClient.createOrder({
        merchant_id: draft.merchantId,
        items_summary: draft.item,
        pickup_address: draft.shop,
        dropoff_address: draft.address,
        required_delivery_at: dueAt.toISOString(),
        pickup_x: draft.point[0],
        pickup_y: draft.point[1],
        dropoff_x: draft.drop[0],
        dropoff_y: draft.drop[1],
        route_points: [draft.point, draft.drop],
      })
      if (modeRef.current !== 'api') return undefined
      await refreshApi(true)
      return mapApiOrders([created])[0]
    } finally {
      setBusy(false)
    }
  }

  async function handleAccept(id: number, prep: number) {
    if (mode === 'sim') {
      setBook(book.map(order =>
        order.id === id ? { ...order, stage: '待派单', prep } : order))
      return
    }
    setBusy(true)
    try {
      const accepted = await apiClient.acceptOrder(id, prep)
      if (modeRef.current !== 'api') return
      await refreshApi(true)
      if (accepted.dispatch_notes?.length) {
        setRuleNotes(accepted.dispatch_notes)
      } else {
        setRuleNotes([`#${accepted.order_no} 已接单，当前为待派单。请到实验页选择一种策略再执行。`])
      }
    } catch (error) {
      if (modeRef.current !== 'api') return
      setLoadError(error instanceof ApiError ? error.detail : '接单失败')
    } finally {
      setBusy(false)
    }
  }

  function strategyKeyOf(value: string): StrategyKey | null {
    const key = value.toLowerCase()
    if (key === 'greedy' || key === 'grab') return 'greedy'
    if (key === 'rules' || key === 'rules_fallback' || key === 'rule') return 'rules_fallback'
    if (key === 'ga' || key === 'genetic') return 'genetic'
    return null
  }

  function rememberRun(
    strategy: StrategyKey,
    entry: StrategyRunResult,
    replaceOthers = false,
  ) {
    setRunResults(current => (replaceOthers
      ? { [strategy]: entry }
      : { ...current, [strategy]: entry }))
  }

  async function handleAssign(strategy: StrategyKey) {
    setLastStrategy(strategy)
    if (mode === 'sim') {
      if (strategy === 'genetic') {
        const placeholder = previewGeneticPlaceholder(book)
        setRuleNotes(placeholder.notes)
        rememberRun(strategy, {
          metrics: placeholder.metrics,
          notes: placeholder.notes,
          assignments: [],
          source: '占位',
        })
        return
      }
      const preview = strategy === 'greedy'
        ? previewGreedy(book, fleetRiders)
        : previewRules(book, fleetRiders)
      setBook(preview.orders.map(withAtlasRoute))
      setRuleNotes(preview.notes)
      setAppliedName(modeName(strategy))
      rememberRun(strategy, {
        metrics: runResults[strategy]?.metrics ?? preview.metrics,
        notes: preview.notes,
        assignments: preview.assignments.map(item => ({
          orderNo: item.orderNo,
          rider: item.rider,
          branch: item.branch,
          reason: item.reason,
        })),
        source: '仿真',
      })
      return
    }
    setBusy(true)
    try {
      const result = await apiClient.runDispatch(strategy)
      const notes = result.notes.length ? result.notes : [result.message]
      setRuleNotes(notes)
      await refreshApi(true)
      const ordersNow = await apiClient.listOrders().then(rows => mapApiOrders(rows).map(withAtlasRoute)).catch(() => book)
      const riderName = new globalThis.Map(fleetRiders.map(rider => [rider.id, rider.name]))
      const orderNo = new globalThis.Map(book.map(order => [order.id, order.orderNo ?? String(order.id)]))
      rememberRun(strategy, {
        // 执行后待派池已空，指标继续沿用刚才对比时同一批待派单的规划结果。
        // 另外两张卡保留对比结果，方便对照为什么选了这一种。
        metrics: runResults[strategy]?.metrics ?? computeMetrics(ordersNow),
        notes,
        assignments: (result.assignments ?? []).map(item => ({
          orderNo: orderNo.get(item.order_id) ?? String(item.order_id),
          rider: riderName.get(item.rider_id) ?? String(item.rider_id),
          branch: item.branch ?? '',
          reason: item.reason ?? '',
        })),
        source: '实测',
      })
      setAppliedName(modeName(result.strategy || strategy))
    } catch (error) {
      setRuleNotes([error instanceof ApiError ? error.detail : '派单失败'])
    } finally {
      setBusy(false)
    }
  }

  async function handleCompare() {
    if (mode === 'sim') {
      const previews = previewAllStrategies(book, fleetRiders)
      setRunResults(Object.fromEntries(
        previews.map(item => [item.strategy, {
          metrics: item.metrics,
          notes: item.notes,
          assignments: item.assignments.map(row => ({
            orderNo: row.orderNo,
            rider: row.rider,
            branch: row.branch,
            reason: row.reason,
          })),
          source: item.strategy === 'genetic' ? '占位' : '仿真',
          explanation: item.placeholder,
        }]),
      ))
      setRuleNotes([
        '仿真对比是本地干跑，不会请求后端。规则名称与 API 派单一致。指标只统计这一批待派单。',
        ...previews.flatMap(item => item.notes),
      ])
      return
    }
    setBusy(true)
    try {
      const remote = await apiClient.compareDispatch()
      if (remote?.strategies?.length) {
        const next: Partial<Record<StrategyKey, StrategyRunResult>> = {}
        for (const row of remote.strategies) {
          const key = strategyKeyOf(row.ui_key || row.strategy)
          if (!key) continue
          next[key] = {
            notes: row.notes ?? [],
            source: '实测',
            explanation: row.explanation,
            assignments: (row.assignments ?? []).map(item => ({
              orderNo: item.order_no,
              rider: item.rider_name,
              branch: item.branch ?? '',
              reason: item.reason ?? '',
            })),
            metrics: {
              orderCount: book.length,
              pendingAccept: book.filter(o => o.stage === '待接单').length,
              pendingDispatch: remote.pending_count ?? book.filter(o => o.stage === '待派单').length,
              delivering: book.filter(o => o.stage === '配送中').length,
              lateCount: row.late_count ?? 0,
              overtimeRate: row.overtime_rate ?? null,
              totalKm: row.total_distance_km ?? computeMetrics(book).totalKm,
              totalEtaMinutes: row.total_duration_minutes ?? null,
            },
          }
        }
        setRunResults(next)
        setRuleNotes([
          remote.relationship || '已用后端对同一批待派单做规划对比，没有写库。要落地请点某一策略的「执行」。',
        ])
        return
      }
      setRuleNotes(['后端没有返回策略对比结果。请确认 API 已包含 POST /api/dispatch/compare。'])
    } catch (error) {
      setRuleNotes([error instanceof ApiError ? error.detail : '策略对比失败'])
    } finally {
      setBusy(false)
    }
  }

  async function handleResetDemo() {
    if (mode !== 'api') return
    const ok = window.confirm('恢复演示会覆盖当前库里的商家、骑手和订单，并重新写入江湾种子（含待派单）。确定继续？')
    if (!ok) return
    setBusy(true)
    try {
      const result = await apiClient.resetDemo(true)
      setRuleNotes([result.message, `待派单 ${result.pending_dispatch} 笔。`])
      setRunResults({})
      setAppliedName(null)
      await refreshApi(true)
    } catch (error) {
      setRuleNotes([error instanceof ApiError ? error.detail : '演示重置失败'])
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
            <HStack gap={1} className="mode-switch" aria-label="数据来源">
              <button type="button" aria-pressed={mode === 'api'} onClick={() => switchMode('api')}>API</button>
              <button type="button" aria-pressed={mode === 'sim'} onClick={() => switchMode('sim')}>仿真</button>
            </HStack>
            <small className="sim">
              {mode === 'api'
                ? (simApiNote || '对接 FastAPI')
                : '本地仿真'}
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
        {mode === 'api' && loadError && (
          <HStack className="banner error" gap={3} align="center" padding={4}>
            <p role="alert">{loadError}</p>
            <Button label="重试" onClick={() => { void refreshApi() }} />
            <Button label="改用仿真" onClick={() => switchMode('sim')} />
          </HStack>
        )}
        {mode === 'api' && loading && !loadError && (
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
          onAccept={(id, prep) => { void handleAccept(id, prep) }} />}
        {view === '骑手' && <RiderDesk orders={book} riders={fleetRiders} onRoute={showRoute} />}
        {view === '实验' && <ExperimentDesk
          orders={book}
          riders={fleetRiders}
          notes={ruleNotes}
          busy={busy}
          lastStrategy={lastStrategy}
          appliedName={appliedName}
          mode={mode}
          runResults={runResults}
          onAssign={strategy => { void handleAssign(strategy) }}
          onCompare={() => { void handleCompare() }}
          onResetDemo={() => { void handleResetDemo() }}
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
