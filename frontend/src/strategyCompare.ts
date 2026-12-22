import {
  orderLabel,
  riders as seedRiders,
  type Order,
  type Rider,
  isDeliveringStage,
} from './scenario'
import type { DispatchMetrics } from './metrics'
import { computeMetrics } from './metrics'

export type StrategyKey = 'greedy' | 'rules_fallback' | 'genetic'

export type StrategyPreview = {
  strategy: StrategyKey
  label: string
  notes: string[]
  orders: Order[]
  metrics: DispatchMetrics
  /** true = 仅前端预演，未写回后端 */
  dryRun: boolean
  /** genetic 等尚未可用时的占位说明 */
  placeholder?: string
}

function pickup(order: Order): [number, number] {
  return order.route[0] ?? [500, 400]
}

function distance(rider: Rider, order: Order): number {
  const [x, y] = pickup(order)
  return Math.hypot(rider.anchor[0] - x, rider.anchor[1] - y)
}

/** 用骑手负载与取送距离粗算预计送达（演示用，非引擎权威结果）。 */
function estimateEta(due: string, toPickup: number, km: number, load: number): string {
  const match = /^(\d{1,2}):(\d{2})$/.exec(due.trim())
  if (!match) return due
  const dueMins = Number(match[1]) * 60 + Number(match[2])
  // 假设「现在」大约在要求送达前 25 分钟；负载与路程推高到达时刻。
  const now = dueMins - 25
  const travel = Math.round(toPickup / 90 * 10 + km * 8 + load * 12)
  const arrive = now + travel
  const h = Math.floor(((arrive % (24 * 60)) + 24 * 60) % (24 * 60) / 60)
  const m = ((arrive % 60) + 60) % 60
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`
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

/** 前端干跑：贪心 = 每单派给离取餐点最近的骑手。 */
export function previewGreedy(source: Order[], fleet: Rider[] = seedRiders): StrategyPreview {
  const pending = source.filter(order => order.stage === '待派单')
    .sort((a, b) => a.due.localeCompare(b.due) || a.id - b.id)
  if (!pending.length || !fleet.length) {
    const orders = source
    return {
      strategy: 'greedy',
      label: '骑手抢单',
      notes: [!pending.length ? '没有待派订单。' : '没有可用骑手。'],
      orders,
      metrics: computeMetrics(orders),
      dryRun: true,
    }
  }
  const load = new Map(fleet.map(rider => [
    rider.name,
    source.filter(order => order.rider === rider.name && isDeliveringStage(order.stage)).length,
  ]))
  const chosen = new Map<number, { rider: string; note: string; eta: string }>()
  for (const order of pending) {
    const pick = [...fleet].sort((a, b) => distance(a, order) - distance(b, order) || a.name.localeCompare(b.name))[0]
    const loadNow = load.get(pick.name) ?? 0
    const dist = distance(pick, order)
    chosen.set(order.id, {
      rider: pick.name,
      note: `#${orderLabel(order)} 要求 ${order.due} 前送达，贪心派给距取餐点最近的${pick.name}`,
      eta: estimateEta(order.due, dist, order.km, loadNow),
    })
    load.set(pick.name, loadNow + 1)
  }
  const { orders, notes } = applyAssignments(source, chosen)
  return {
    strategy: 'greedy',
    label: '骑手抢单',
    notes,
    orders,
    metrics: computeMetrics(orders),
    dryRun: true,
  }
}

/** 前端干跑：规则保底（临近超时 → 在手少 → 距离）。 */
export function previewRules(source: Order[], fleet: Rider[] = seedRiders): StrategyPreview {
  const pending = source.filter(order => order.stage === '待派单')
    .sort((a, b) => a.due.localeCompare(b.due) || a.id - b.id)
  if (!pending.length || !fleet.length) {
    const orders = source
    return {
      strategy: 'rules_fallback',
      label: '规则保底',
      notes: [!pending.length ? '没有待派订单。待接单要先由商家填写出餐时间并接单。' : '没有可用骑手。'],
      orders,
      metrics: computeMetrics(orders),
      dryRun: true,
    }
  }
  const load = new Map(fleet.map(rider => [
    rider.name,
    source.filter(order => order.rider === rider.name && isDeliveringStage(order.stage)).length,
  ]))
  const chosen = new Map<number, { rider: string; note: string; eta: string }>()
  for (const order of pending) {
    const ranked = fleet.map(rider => ({
      rider,
      load: load.get(rider.name) ?? 0,
      distance: distance(rider, order),
    })).sort((a, b) => a.load - b.load || a.distance - b.distance)
    const pick = ranked[0]
    const tied = ranked.filter(item => item.load === pick.load).length > 1
    chosen.set(order.id, {
      rider: pick.rider.name,
      note: `#${orderLabel(order)} 要求 ${order.due} 前送达，派给${pick.rider.name}（临近超时优先后：${tied ? '在手单相同，离取餐点更近' : '在手单更少'}）`,
      eta: estimateEta(order.due, pick.distance, order.km, pick.load),
    })
    load.set(pick.rider.name, pick.load + 1)
  }
  const { orders, notes } = applyAssignments(source, chosen)
  return {
    strategy: 'rules_fallback',
    label: '规则保底',
    notes,
    orders,
    metrics: computeMetrics(orders),
    dryRun: true,
  }
}

/**
 * 前端干跑无法本地跑 GA：指标留空，提示走 API「执行遗传」或 /dispatch/compare。
 * Stream B 已合入 main 后，API 模式 `strategy=ga|genetic` 为真实求解。
 */
export function previewGeneticPlaceholder(source: Order[]): StrategyPreview {
  return {
    strategy: 'genetic',
    label: '遗传调度',
    notes: ['前端干跑不含 GA 求解；请在 API 模式下点「执行遗传」写入真实派单结果。'],
    orders: source,
    metrics: computeMetrics(source),
    dryRun: true,
    placeholder: '干跑无 GA；API：POST /api/dispatch/run strategy=ga（兼容 genetic）',
  }
}

export function previewAllStrategies(source: Order[], fleet: Rider[] = seedRiders): StrategyPreview[] {
  return [
    previewGreedy(source, fleet),
    previewRules(source, fleet),
    previewGeneticPlaceholder(source),
  ]
}
