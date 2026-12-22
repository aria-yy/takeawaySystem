import { Heading } from '@astryxdesign/core/Heading'
import { HStack } from '@astryxdesign/core/HStack'
import { VStack } from '@astryxdesign/core/VStack'
import { Button } from '@astryxdesign/core/Button'
import { formatMinutes, formatRate, type DispatchMetrics } from './metrics'
import { type StrategyKey } from './strategyCompare'
import { type Order, type Rider } from './scenario'
import { branchLabel, relationshipCopy, strategyCopy } from './ruleCopy'

export type ResultSource = '实测' | '仿真' | '干跑' | '占位'

export type StrategyRunResult = {
  metrics: DispatchMetrics
  notes: string[]
  assignments: Array<{
    orderNo: string
    rider: string
    branch: string
    reason: string
  }>
  source: ResultSource
  explanation?: string
}

function MetricRows({ metrics, emptyHint }: { metrics: DispatchMetrics; emptyHint?: string }) {
  const rows = [
    { label: '超时单数', value: String(metrics.lateCount) },
    { label: '超时率', value: formatRate(metrics.overtimeRate) },
    { label: '总配送时长', value: formatMinutes(metrics.totalEtaMinutes) },
    { label: '总路程', value: `${metrics.totalKm} km` },
  ]
  return (
    <>
      {rows.map(row => (
        <HStack key={row.label} align="center" gap={3} className="metric">
          <b>{row.label}</b><span>{row.value}</span>
        </HStack>
      ))}
      {emptyHint && <p className="lede">{emptyHint}</p>}
    </>
  )
}

const emptyMetrics = (orders: Order[], pending: number): DispatchMetrics => ({
  orderCount: orders.length,
  pendingAccept: orders.filter(order => order.stage === '待接单').length,
  pendingDispatch: pending,
  delivering: orders.filter(order => order.stage === '配送中').length,
  lateCount: 0,
  overtimeRate: null,
  totalKm: 0,
  totalEtaMinutes: null,
})

export function ExperimentDesk({
  orders,
  riders,
  notes,
  busy,
  lastStrategy,
  appliedName,
  mode,
  runResults,
  onAssign,
  onCompare,
  onResetDemo,
}: {
  orders: Order[]
  riders: Rider[]
  notes: string[]
  busy?: boolean
  lastStrategy?: StrategyKey | null
  appliedName?: string | null
  mode: 'api' | 'sim'
  runResults?: Partial<Record<StrategyKey, StrategyRunResult>>
  onAssign: (strategy: StrategyKey) => void
  onCompare: () => void
  onResetDemo?: () => void
}) {
  const pending = orders.filter(order => order.stage === '待派单').length
  const pendingAccept = orders.filter(order => order.stage === '待接单').length
  const keys: StrategyKey[] = ['greedy', 'rules_fallback', 'genetic']

  return (
    <VStack gap={5} padding={6} className="directory experiment">
      <Heading level={1}>实验对照</Heading>
      <p className="lede">{relationshipCopy}</p>
      <p className="lede">
        当前数据来自{mode === 'api' ? ' API 实测' : ' 本地仿真'}。
        当前 {orders.length} 笔：待接单 {pendingAccept}，待派单 {pending}，配送中 {orders.filter(o => o.stage === '配送中').length}。
        {appliedName
          ? ` 当前已应用到订单上的策略：${appliedName}。`
          : ' 还没有从本页执行过策略；已在配送中的订单可能来自更早的自动派单或演示种子。'}
      </p>
      {!pending && (
        <VStack gap={2}>
          <p className="lede">
            现在没有待派单，所以不能执行派单。请先下单并由商家接单（接单后会停在待派单），
            {mode === 'api' ? '或恢复江湾演示数据后再对比。' : '或切回仿真后刷新页面重新载入样例。'}
          </p>
          {mode === 'api' && onResetDemo && (
            <Button
              label={busy ? '恢复中…' : '恢复演示待派单'}
              isDisabled={!!busy}
              onClick={onResetDemo}
            />
          )}
        </VStack>
      )}
      {!orders.length && <p className="lede">暂无订单可对照。请先下单并由商家接单，或确认 API 已启动。</p>}
      <HStack gap={3} wrap="wrap" align="center">
        <Button
          label={busy ? '对比中…' : '刷新策略对比'}
          variant="primary"
          isDisabled={!!busy || !orders.length}
          onClick={onCompare}
        />
        <small className="lede">
          {mode === 'api'
            ? '对比调用后端规划，三种策略看同一批待派单，不会写库。'
            : '仿真对比是本地干跑，遗传调度需到 API 模式查看后端求解。'}
        </small>
      </HStack>
      <HStack gap={4} align="stretch" wrap="wrap" className="strategies">
        {keys.map(strategy => {
          const meta = strategyCopy[strategy]
          const ran = runResults?.[strategy]
          const metrics = ran?.metrics ?? emptyMetrics(orders, pending)
          const source = ran?.source ?? '待运行'
          return (
            <article key={strategy}>
              <HStack align="center" gap={2} justify="between">
                <strong>{meta.name}</strong>
                <small className="stage waiting">{source}</small>
              </HStack>
              <p>{ran?.explanation || meta.detail}</p>
              {source === '占位' ? (
                <p className="lede">仿真模式不算遗传指标。请切到 API 后点「刷新策略对比」，这里会显示后端规划结果。</p>
              ) : (
                <MetricRows
                  metrics={metrics}
                  emptyHint={ran ? undefined : '尚未对比或执行。点「刷新策略对比」查看规划结果。'}
                />
              )}
              {!!ran?.assignments.length && (
                <VStack gap={1} className="assignment-list">
                  <b>派给谁、为什么</b>
                  {ran.assignments.map(item => (
                    <small key={`${strategy}-${item.orderNo}`}>
                      #{item.orderNo} → {item.rider}
                      {item.branch ? ` · ${branchLabel[item.branch] ?? item.branch}` : ''}
                      {item.reason ? ` · ${item.reason}` : ''}
                    </small>
                  ))}
                </VStack>
              )}
              <Button
                label={
                  busy && lastStrategy === strategy
                    ? '派单中…'
                    : pending
                      ? `执行${meta.name}`
                      : '无待派单'
                }
                variant="primary"
                isDisabled={!!busy || !pending}
                onClick={() => onAssign(strategy)}
              />
            </article>
          )
        })}
      </HStack>
      {!!riders.length && (
        <p className="lede">可用骑手 {riders.length} 名。规则保底会把他们的在手单和正在服务的商家算进去。</p>
      )}
      {!!notes.length && (
        <VStack gap={2}>
          <Heading level={3}>最近一次说明</Heading>
          {notes.map(note => <p className="lede" key={note}>{note}</p>)}
        </VStack>
      )}
    </VStack>
  )
}
