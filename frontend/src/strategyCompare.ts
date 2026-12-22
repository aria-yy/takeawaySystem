import {
  orderLabel,
  riders as seedRiders,
  type Order,
  type Rider,
} from './scenario'
import type { DispatchMetrics } from './metrics'
import { computeMetrics } from './metrics'
import {
  RULE_URGENT_MINUTES,
  formatDispatchNote,
  rulesReason,
} from './ruleCopy'

export type StrategyKey = 'greedy' | 'rules_fallback' | 'genetic'

export type AssignmentExplain = {
  orderId: number
  orderNo: string
  rider: string
  branch: string
  reason: string
  note: string
}

export type StrategyPreview = {
  strategy: StrategyKey
  label: string
  notes: string[]
  orders: Order[]
  metrics: DispatchMetrics
  assignments: AssignmentExplain[]
  dryRun: boolean
  placeholder?: string
}

function pickup(order: Order): [number, number] {
  return order.route[0] ?? [500, 400]
}

function distance(rider: Rider, order: Order): number {
  const [x, y] = pickup(order)
  return Math.hypot(rider.anchor[0] - x, rider.anchor[1] - y)
}

function dueMinutes(due: string): number | null {
  const match = /^(\d{1,2}):(\d{2})$/.exec(due.trim())
  if (!match) return null
  return Number(match[1]) * 60 + Number(match[2])
}

function shanghaiNowMinutes(): number {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Shanghai',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).formatToParts(new Date())
  const hour = Number(parts.find(part => part.type === 'hour')?.value ?? '0')
  const minute = Number(parts.find(part => part.type === 'minute')?.value ?? '0')
  return hour * 60 + minute
}

function estimateEta(due: string, toPickup: number, km: number, load: number): string {
  const dueMins = dueMinutes(due)
  if (dueMins == null) return due
  // 与 API 对比一样按当前时刻估到达，避免把「要求送达前 25 分钟」当成现在。
  const now = shanghaiNowMinutes()
  const travel = Math.round(toPickup / 90 * 10 + km * 8 + load * 12)
  const arrive = now + travel
  const h = Math.floor(((arrive % (24 * 60)) + 24 * 60) % (24 * 60) / 60)
  const m = ((arrive % 60) + 60) % 60
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`
}

/** 对比卡只统计这一批待派单，不把已在配送中的种子单算进总路程/超时。 */
function pendingPlanMetrics(source: Order[], planned: Order[]): DispatchMetrics {
  const pendingIds = new Set(
    source.filter(order => order.stage === '待派单').map(order => order.id),
  )
  const batch = planned.filter(order => pendingIds.has(order.id))
  const scored = computeMetrics(batch)
  const snapshot = computeMetrics(source)
  return {
    ...snapshot,
    lateCount: scored.lateCount,
    overtimeRate: scored.overtimeRate,
    totalKm: scored.totalKm,
    totalEtaMinutes: scored.totalEtaMinutes,
  }
}

function applyAssignments(
  source: Order[],
  chosen: Map<number, { rider: string; note: string; eta: string }>,
): { orders: Order[]; notes: string[] } {
  return {
    notes: [...chosen.values()].map(item => item.note),
    orders: source.map(order => {
      const pick = chosen.get(order.id)
      if (!pick) return order
      return {
        ...order,
        rider: pick.rider,
        stage: '配送中' as const,
        progress: Math.max(order.progress, 0.08),
        eta: pick.eta,
      }
    }),
  }
}

function pendingSorted(source: Order[]): Order[] {
  return source.filter(order => order.stage === '待派单')
    .sort((a, b) => a.due.localeCompare(b.due) || a.id - b.id)
}

function riderLoad(source: Order[], fleet: Rider[]): Map<string, number> {
  return new Map(fleet.map(rider => [
    rider.name,
    source.filter(order => order.rider === rider.name && order.stage === '配送中').length,
  ]))
}

function servingShops(source: Order[], fleet: Rider[]): Map<string, Set<string>> {
  const map = new Map(fleet.map(rider => [rider.name, new Set<string>()]))
  for (const order of source) {
    if (order.stage === '配送中' && order.rider && map.has(order.rider)) {
      map.get(order.rider)!.add(order.shop)
    }
  }
  return map
}

export function previewGreedy(source: Order[], fleet: Rider[] = seedRiders): StrategyPreview {
  const pending = pendingSorted(source)
  if (!pending.length || !fleet.length) {
    return {
      strategy: 'greedy',
      label: '骑手抢单',
      notes: [!pending.length ? '没有待派订单。' : '没有可用骑手。'],
      orders: source,
      metrics: computeMetrics(source),
      assignments: [],
      dryRun: true,
    }
  }
  const load = riderLoad(source, fleet)
  const chosen = new Map<number, { rider: string; note: string; eta: string }>()
  const assignments: AssignmentExplain[] = []
  for (const order of pending) {
    const pick = [...fleet].sort((a, b) => distance(a, order) - distance(b, order) || a.name.localeCompare(b.name))[0]
    const loadNow = load.get(pick.name) ?? 0
    const dist = distance(pick, order)
    const reason = '骑手抢单：距取餐点最近'
    const note = formatDispatchNote(orderLabel(order), order.due, pick.name, 'greedy_nearest', reason)
    chosen.set(order.id, {
      rider: pick.name,
      note,
      eta: estimateEta(order.due, dist, order.km, loadNow),
    })
    assignments.push({
      orderId: order.id,
      orderNo: orderLabel(order),
      rider: pick.name,
      branch: 'greedy_nearest',
      reason,
      note,
    })
    load.set(pick.name, loadNow + 1)
  }
  const { orders, notes } = applyAssignments(source, chosen)
  return {
    strategy: 'greedy',
    label: '骑手抢单',
    notes,
    orders,
    metrics: pendingPlanMetrics(source, orders),
    assignments,
    dryRun: true,
  }
}

/** 与后端 RulesPlanner 相同的优先级：临近超时 → 同店拼单 → 负载/距离。 */
export function previewRules(source: Order[], fleet: Rider[] = seedRiders): StrategyPreview {
  const pending = pendingSorted(source)
  if (!pending.length || !fleet.length) {
    return {
      strategy: 'rules_fallback',
      label: '规则保底',
      notes: [!pending.length ? '没有待派订单。待接单要先由商家填写出餐时间并接单。' : '没有可用骑手。'],
      orders: source,
      metrics: computeMetrics(source),
      assignments: [],
      dryRun: true,
    }
  }
  const load = riderLoad(source, fleet)
  const affinity = servingShops(source, fleet)
  const nowMins = shanghaiNowMinutes()
  const chosen = new Map<number, { rider: string; note: string; eta: string }>()
  const assignments: AssignmentExplain[] = []
  for (const order of pending) {
    const due = dueMinutes(order.due)
    const urgent = due != null && due <= nowMins + RULE_URGENT_MINUTES
    let pick = fleet[0]
    let branch = 'load_balance'
    let tied = false
    if (urgent) {
      pick = [...fleet].sort((a, b) => distance(a, order) - distance(b, order) || a.name.localeCompare(b.name))[0]
      branch = 'urgent'
    } else {
      const batch = fleet.filter(rider => affinity.get(rider.name)?.has(order.shop))
      if (batch.length) {
        pick = [...batch].sort((a, b) =>
          (load.get(a.name) ?? 0) - (load.get(b.name) ?? 0)
          || distance(a, order) - distance(b, order)
          || a.name.localeCompare(b.name))[0]
        branch = 'batch_merchant'
      } else {
        const ranked = fleet.map(rider => ({
          rider,
          load: load.get(rider.name) ?? 0,
          distance: distance(rider, order),
        })).sort((a, b) => a.load - b.load || a.distance - b.distance || a.rider.name.localeCompare(b.rider.name))
        pick = ranked[0].rider
        tied = ranked.filter(item => item.load === ranked[0].load).length > 1
        branch = 'load_balance'
      }
    }
    const reason = rulesReason(branch, tied)
    const note = formatDispatchNote(orderLabel(order), order.due, pick.name, branch, reason)
    const dist = distance(pick, order)
    const loadNow = load.get(pick.name) ?? 0
    chosen.set(order.id, {
      rider: pick.name,
      note,
      eta: estimateEta(order.due, dist, order.km, loadNow),
    })
    assignments.push({
      orderId: order.id,
      orderNo: orderLabel(order),
      rider: pick.name,
      branch,
      reason,
      note,
    })
    load.set(pick.name, loadNow + 1)
    affinity.get(pick.name)?.add(order.shop)
  }
  const { orders, notes } = applyAssignments(source, chosen)
  return {
    strategy: 'rules_fallback',
    label: '规则保底',
    notes,
    orders,
    metrics: pendingPlanMetrics(source, orders),
    assignments,
    dryRun: true,
  }
}

export function previewGeneticPlaceholder(source: Order[]): StrategyPreview {
  return {
    strategy: 'genetic',
    label: '遗传调度',
    notes: ['仿真模式不能在浏览器里跑遗传算法，点「执行遗传调度」也不会写入。请切到 API，点「刷新策略对比」看后端规划，再点「执行遗传调度」落地。'],
    orders: source,
    metrics: {
      orderCount: source.length,
      pendingAccept: source.filter(order => order.stage === '待接单').length,
      pendingDispatch: source.filter(order => order.stage === '待派单').length,
      delivering: source.filter(order => order.stage === '配送中').length,
      lateCount: 0,
      overtimeRate: null,
      totalKm: 0,
      totalEtaMinutes: null,
    },
    assignments: [],
    dryRun: true,
    placeholder: '仿真干跑不含遗传求解；API 对比会返回真实规划，且不会写库。',
  }
}

export function previewAllStrategies(source: Order[], fleet: Rider[] = seedRiders): StrategyPreview[] {
  return [
    previewGreedy(source, fleet),
    previewRules(source, fleet),
    previewGeneticPlaceholder(source),
  ]
}
