import { Heading } from '@astryxdesign/core/Heading'
import { HStack } from '@astryxdesign/core/HStack'
import { VStack } from '@astryxdesign/core/VStack'
import { Button } from '@astryxdesign/core/Button'
import { type Order } from './scenario'

const strategies = [
  { name: '骑手抢单', detail: '谁离取餐点近谁接。容易挤在同一片区，作为对照基线。' },
  { name: '规则保底', detail: '三条分支：临近超时的先派，在手单少的优先，相同负载再比距离。' },
  { name: '遗传调度', detail: '把骑手分配和取送顺序放在一起求解，目标是少超时，再缩短总配送时长。' },
]

export function ExperimentDesk({ orders, notes, busy, onAssign }: {
  orders: Order[]
  notes: string[]
  busy?: boolean
  onAssign: () => void
}) {
  const count = (stage: Order['stage']) => orders.filter(order => order.stage === stage).length
  const late = orders.filter(order => order.eta && order.eta > order.due).length
  const pending = count('待派单')
  return (
    <VStack gap={5} padding={6} className="directory experiment">
      <Heading level={1}>实验对照</Heading>
      <p className="lede">
        同一批订单以后会分别跑三种策略。超时单数、超时率和总配送时长等引擎跑完再填，这里不预写提升比例。
        当前样例 {orders.length} 笔：待接单 {count('待接单')}，待派单 {pending}，配送中 {count('配送中')}。
        已有预计时间的订单里，晚于要求送达的有 {late} 笔。
      </p>
      {!orders.length && <p className="lede">暂无订单可对照。请先下单并由商家接单，或确认 API 已启动。</p>}
      <HStack gap={4} align="stretch" wrap="wrap" className="strategies">
        {strategies.map(strategy => (
          <article key={strategy.name}>
            <strong>{strategy.name}</strong>
            <p>{strategy.detail}</p>
            {['超时单数', '超时率', '总配送时长'].map(metric => (
              <HStack key={metric} align="center" gap={3} className="metric">
                <b>{metric}</b><span>待引擎运行</span>
              </HStack>
            ))}
            {strategy.name === '规则保底' && (
              <Button
                label={busy ? '派单中…' : pending ? '按规则预派' : '无待派单'}
                variant="primary"
                isDisabled={!!busy || !pending}
                onClick={onAssign}
              />
            )}
          </article>
        ))}
      </HStack>
      {!!notes.length && (
        <VStack gap={2}>
          <Heading level={3}>这次规则预派</Heading>
          {notes.map(note => <p className="lede" key={note}>{note}</p>)}
        </VStack>
      )}
    </VStack>
  )
}
