/** 三种策略与规则保底分支的统一中文说明（仿真干跑与 API 派单共用）。 */

export const RULE_URGENT_MINUTES = 20

export const strategyCopy = {
  greedy: {
    name: '骑手抢单',
    detail: '对照基线：每单派给距取餐点最近的骑手，不考虑在手单。三种策略互斥，一次只执行一种。',
  },
  rules_fallback: {
    name: '规则保底',
    detail:
      '内部按优先级选骑手：① 临近超时（约 20 分钟内）派最近骑手；② 否则若已有骑手在送同一商家，同店拼单；③ 再不然选在手单更少的，负载相同再比谁离取餐点更近。',
  },
  genetic: {
    name: '遗传调度',
    detail: '把骑手分配和取送顺序放在一起求解，先减少超时单，再缩短总配送时长。与另外两种策略互斥。',
  },
} as const

export const relationshipCopy =
  '骑手抢单、规则保底、遗传调度是三种可互换的派单策略，不是三层叠在一起跑。对比只规划、不改订单；点某一张卡上的「执行」才会把那一种结果派出去。优先级只存在于规则保底内部。'

export const branchLabel: Record<string, string> = {
  urgent: '临近超时',
  batch_merchant: '同店拼单',
  load_balance: '负载均衡',
  greedy_nearest: '骑手抢单',
  ga: '遗传调度',
}

export function rulesReason(branch: string, tied = false): string {
  if (branch === 'urgent') return '临近超时：派给距取餐点最近的骑手'
  if (branch === 'batch_merchant') return '同店拼单：派给已服务该商家的骑手'
  if (tied) return '负载均衡：在手单相同，离取餐点更近'
  return '负载均衡：在手单更少'
}

export function formatDispatchNote(
  orderNo: string,
  due: string,
  rider: string,
  branch: string,
  reason: string,
): string {
  const label = branchLabel[branch]
  const detail = label ? `${label}：${reason.replace(/^[^：]+：/, '')}` : reason
  return `#${orderNo} 要求 ${due} 前送达，派给${rider}（${detail}）`
}

export function modeName(mode: string | null | undefined): string {
  const key = (mode || '').toLowerCase()
  if (key === 'greedy' || key === 'grab') return '骑手抢单'
  if (key === 'rules' || key === 'rules_fallback' || key === 'rule') return '规则保底'
  if (key === 'ga' || key === 'genetic') return '遗传调度'
  return mode || '尚未执行'
}
