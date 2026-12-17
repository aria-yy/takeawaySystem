import { HStack } from '@astryxdesign/core/HStack'
import { computeMetrics, formatMinutes, formatRate, type DispatchMetrics } from './metrics'
import type { Order } from './scenario'

export function MetricsStrip({ orders, metrics }: {
  orders?: Order[]
  metrics?: DispatchMetrics
}) {
  const data = metrics ?? computeMetrics(orders ?? [])
  const cells = [
    { label: '订单', value: String(data.orderCount) },
    { label: '待派单', value: String(data.pendingDispatch) },
    { label: '配送中', value: String(data.delivering) },
    { label: '超时单', value: String(data.lateCount) },
    { label: '超时率', value: formatRate(data.overtimeRate) },
    { label: '总路程', value: `${data.totalKm} km` },
    { label: '配送时长', value: formatMinutes(data.totalEtaMinutes) },
  ]
  return (
    <HStack className="metrics-strip" gap={2} align="stretch" wrap="wrap" aria-label="关键调度指标">
      {cells.map(cell => (
        <section key={cell.label} className="metric-chip">
          <small>{cell.label}</small>
          <strong>{cell.value}</strong>
        </section>
      ))}
    </HStack>
  )
}
