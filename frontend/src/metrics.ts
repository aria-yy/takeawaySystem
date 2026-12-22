import { isDeliveringStage, type Order } from './scenario'

/** 调度大屏 / 实验页共用的关键指标。 */
export type DispatchMetrics = {
  orderCount: number
  pendingAccept: number
  pendingDispatch: number
  delivering: number
  lateCount: number
  overtimeRate: number | null
  totalKm: number
  totalEtaMinutes: number | null
}

function parseClock(value: string | undefined): number | null {
  if (!value || value === '—') return null
  const match = /^(\d{1,2}):(\d{2})$/.exec(value.trim())
  if (!match) return null
  return Number(match[1]) * 60 + Number(match[2])
}

/** 从当前订单快照汇总超时率、总路程等；无预计送达时不算入超时。 */
export function computeMetrics(orders: Order[]): DispatchMetrics {
  const pendingAccept = orders.filter(order => order.stage === '待接单').length
  const pendingDispatch = orders.filter(order => order.stage === '待派单').length
  const delivering = orders.filter(order => isDeliveringStage(order.stage)).length
  const withEta = orders.filter(order => order.eta && order.due && order.due !== '—')
  const scored = orders.filter(order =>
    order.overdue != null || (order.eta && order.due && order.due !== '—'))
  const lateCount = scored.filter(order => {
    if (order.overdue != null) return order.overdue
    const eta = parseClock(order.eta)
    const due = parseClock(order.due)
    return eta != null && due != null && eta > due
  }).length
  const totalKm = Math.round(orders.reduce((sum, order) => sum + (order.km || 0), 0) * 10) / 10
  // 配送时长：优先用高德真实路网耗时（含实时路况系数）求和；
  // 无真实耗时时退回 eta/due 差的粗略估计（仅演示兜底）。
  const withRealDuration = orders.filter(order => order.realDuration != null && order.realDuration > 0)
  let totalEtaMinutes: number | null = null
  if (withRealDuration.length) {
    totalEtaMinutes = Math.round(
      withRealDuration.reduce((sum, order) => sum + (order.realDuration || 0), 0),
    )
  } else if (withEta.length) {
    let sum = 0
    let counted = 0
    for (const order of withEta) {
      const eta = parseClock(order.eta)
      const due = parseClock(order.due)
      if (eta == null || due == null) continue
      sum += Math.max(1, Math.abs(due - eta) + Math.round(order.km * 8))
      counted += 1
    }
    totalEtaMinutes = counted ? sum : null
  }
  return {
    orderCount: orders.length,
    pendingAccept,
    pendingDispatch,
    delivering,
    lateCount,
    overtimeRate: scored.length ? lateCount / scored.length : null,
    totalKm,
    totalEtaMinutes,
  }
}

export function formatRate(rate: number | null): string {
  if (rate == null) return '—'
  return `${Math.round(rate * 1000) / 10}%`
}

export function formatMinutes(minutes: number | null): string {
  if (minutes == null) return '—'
  return `${minutes} 分`
}
