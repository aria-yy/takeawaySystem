import { useMemo, useState } from 'react'
import { Heading } from '@astryxdesign/core/Heading'
import { HStack } from '@astryxdesign/core/HStack'
import { VStack } from '@astryxdesign/core/VStack'
import { Button } from '@astryxdesign/core/Button'
import { formatMinutes, formatRate, type DispatchMetrics } from './metrics'
import {
  previewAllStrategies,
  type StrategyKey,
  type StrategyPreview,
} from './strategyCompare'
import { isDeliveringStage, type Order, type Rider } from './scenario'

const strategyMeta: Record<StrategyKey, { name: string; detail: string }> = {
  greedy: {
    name: '骑手抢单',
    detail: '谁离取餐点近谁接。容易挤在同一片区，作为对照基线。',
  },
  rules_fallback: {
    name: '规则保底',
    detail: '三条分支：临近超时的先派，在手单少的优先，相同负载再比距离。',
  },
  genetic: {
    name: '遗传调度',
    detail: '把骑手分配和取送顺序放在一起求解，目标是少超时，再缩短总配送时长。',
  },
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

export function ExperimentDesk({
  orders,
  riders,
  notes,
  busy,
  lastStrategy,
  runResults,
  onAssign,
  onCompare,
}: {
  orders: Order[]
  riders: Rider[]
  notes: string[]
  busy?: boolean
  lastStrategy?: StrategyKey | null
  /** 已实际跑过 API/仿真写回后的分策略指标 */
  runResults?: Partial<Record<StrategyKey, {
    metrics: DispatchMetrics
    notes: string[]
    source: '实测' | '干跑' | '占位'
  }>>
  onAssign: (strategy: StrategyKey) => void
  onCompare: () => void
}) {
  const [showDryRun, setShowDryRun] = useState(true)
  const pending = orders.filter(order => order.stage === '待派单').length
  const previews = useMemo(
    () => previewAllStrategies(orders, riders.length ? riders : undefined),
    [orders, riders],
  )

  function cardMetrics(preview: StrategyPreview): {
    metrics: DispatchMetrics
    hint?: string
    source: string
  } {
    const ran = runResults?.[preview.strategy]
    if (ran) {
      return { metrics: ran.metrics, source: ran.source }
    }
    if (preview.strategy === 'genetic' && preview.placeholder) {
      return {
        metrics: preview.metrics,
        hint: preview.placeholder,
        source: '占位',
      }
    }
    if (showDryRun) {
      return {
        metrics: preview.metrics,
        hint: preview.dryRun ? '前端干跑预估（未写库）；点「执行派单」才会调用 API。' : undefined,
        source: '干跑',
      }
    }
    return {
      metrics: {
        orderCount: orders.length,
        pendingAccept: 0,
        pendingDispatch: pending,
        delivering: 0,
        lateCount: 0,
        overtimeRate: null,
        totalKm: 0,
        totalEtaMinutes: null,
      },
      hint: '待引擎运行',
      source: '待运行',
    }
  }

  return (
    <VStack gap={5} padding={6} className="directory experiment">
      <Heading level={1}>实验对照</Heading>
      <p className="lede">
        同一批待派订单可对比三种策略。超时单数、超时率和总配送时长在干跑预估或实际派单后回填，不预写提升比例。
        当前 {orders.length} 笔：待派单 {pending}，配送中 {orders.filter(o => isDeliveringStage(o.stage)).length}。
      </p>
      {!orders.length && <p className="lede">暂无订单可对照。请先下单并由商家接单，或确认 API 已启动。</p>}
      <HStack gap={3} wrap="wrap" align="center">
        <Button
          label={busy ? '对比中…' : '刷新策略对比'}
          variant="primary"
          isDisabled={!!busy || !orders.length}
          onClick={onCompare}
        />
        <Button
          label={showDryRun ? '隐藏干跑预估' : '显示干跑预估'}
          onClick={() => setShowDryRun(value => !value)}
        />
      </HStack>
      <HStack gap={4} align="stretch" wrap="wrap" className="strategies">
        {previews.map(preview => {
          const meta = strategyMeta[preview.strategy]
          const { metrics, hint, source } = cardMetrics(preview)
          const isGenetic = preview.strategy === 'genetic'
          return (
            <article key={preview.strategy}>
              <HStack align="center" gap={2} justify="between">
                <strong>{meta.name}</strong>
                <small className="stage waiting">{source}</small>
              </HStack>
              <p>{meta.detail}</p>
              <MetricRows metrics={metrics} emptyHint={hint} />
              <Button
                label={
                  busy && lastStrategy === preview.strategy
                    ? '派单中…'
                    : isGenetic
                      ? (pending ? '执行遗传' : '无待派单')
                      : pending
                        ? `执行${meta.name}`
                        : '无待派单'
                }
                variant="primary"
                isDisabled={!!busy || !pending}
                onClick={() => onAssign(preview.strategy)}
              />
            </article>
          )
        })}
      </HStack>
      {!!notes.length && (
        <VStack gap={2}>
          <Heading level={3}>最近一次派单说明</Heading>
          {notes.map(note => <p className="lede" key={note}>{note}</p>)}
        </VStack>
      )}
    </VStack>
  )
}
