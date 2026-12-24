export type Point = [number, number]

// A single simulated snapshot. Route coordinates share the atlas's 1000 × 800 viewBox.
export type Stage = '待接单' | '待派单' | '取餐中' | '配送中' | '已送达'

export type Order = {
  id: number
  /** 展示用单号；缺省回退到 id */
  orderNo?: string
  shop: string
  item: string
  address: string
  due: string
  stage: Stage
  prep?: number
  rider?: string
  eta?: string
  /** 分段 ETA：骑手预计到店取餐时刻（有值时为已派单状态） */
  pickupEta?: string
  km: number
  route: Point[]
  progress: number
  merchantId?: number
  riderId?: number
  /** API `is_overdue`；有值时优先于 eta/due 本地推断 */
  overdue?: boolean
  /** 高德真实路网的行驶耗时（分钟，已含实时路况系数）；直线降级时为空 */
  realDuration?: number | null
}

export type Rider = {
  name: string
  anchor: Point
  id?: number
  status?: 'idle' | 'delivering' | 'offline'
}
export type Place = { name: string; point: Point; id?: number }

/** 列表与地图统一的订单标签。 */
export function orderLabel(order: Pick<Order, 'id' | 'orderNo'>) {
  return order.orderNo ?? String(order.id)
}

export const shops: Place[] = [
  { name: '小满饭堂（滨江店）', point: [235, 554] },
  { name: '山野咖啡（湖滨店）', point: [283, 198] },
  { name: '一碗面（长宁路店）', point: [146, 276] },
  { name: '南巷小厨', point: [813, 406] },
  { name: '青柠茶事（南岸店）', point: [630, 600] },
  { name: '阿福生煎', point: [793, 511] },
]

export const addresses: Place[] = [
  { name: '云栖花园 3 栋', point: [754, 244] },
  { name: '时代中心 A 座', point: [702, 302] },
  { name: '金桂里 8 号楼', point: [280, 400] },
  { name: '星河大厦 B 座', point: [551, 222] },
  { name: '书香苑东门', point: [354, 383] },
  { name: '滨江公寓 2 栋', point: [326, 536] },
]

export const dueChoices = ['13:05', '13:20', '13:40']

export const riders: Rider[] = [
  { name: '赵宁', anchor: [455, 274] },
  { name: '陈宇', anchor: [551, 222] },
  { name: '周明远', anchor: [161, 187] },
  { name: '林晓', anchor: [702, 302] },
  { name: '李航', anchor: [775, 598] },
]

export const orders: Order[] = [
  {
    id: 1028, shop: '小满饭堂（滨江店）', item: '番茄牛腩饭', address: '云栖花园 3 栋', due: '12:45',
    stage: '配送中', rider: '陈宇', eta: '12:39', km: 2.6, progress: 0.48,
    route: [[235, 554], [326, 536], [354, 383], [524, 344], [551, 222], [754, 244]],
  },
  {
    id: 1029, shop: '山野咖啡（湖滨店）', item: '冰美式', address: '时代中心 A 座', due: '12:48',
    stage: '待派单', km: 1.9, progress: 0,
    route: [[283, 198], [551, 222], [524, 344], [702, 302]],
  },
  {
    id: 1030, shop: '一碗面（长宁路店）', item: '红烧牛肉面', address: '金桂里 8 号楼', due: '12:50',
    stage: '配送中', rider: '周明远', eta: '12:44', km: 2.1, progress: 0.13,
    route: [[146, 276], [161, 187], [391, 208], [354, 383], [280, 400]],
  },
  {
    id: 1031, shop: '南巷小厨', item: '鱼香肉丝', address: '星河大厦 B 座', due: '12:53',
    stage: '配送中', rider: '林晓', eta: '12:49', km: 2.4, progress: 0.21,
    route: [[813, 406], [833, 272], [702, 302], [524, 344], [551, 222]],
  },
  {
    id: 1032, shop: '青柠茶事（南岸店）', item: '柠檬茶', address: '书香苑东门', due: '12:55',
    stage: '待派单', km: 1.6, progress: 0,
    route: [[630, 600], [570, 500], [326, 536], [354, 383]],
  },
  {
    id: 1033, shop: '阿福生煎', item: '鲜肉生煎', address: '滨江公寓 2 栋', due: '12:58',
    stage: '配送中', rider: '李航', eta: '12:53', km: 2.3, progress: 0.31,
    route: [[793, 511], [775, 598], [630, 600], [570, 500], [326, 536]],
  },
  {
    id: 1034, shop: '小满饭堂（滨江店）', item: '鸡腿套饭', address: '书香苑东门', due: '13:10',
    stage: '待接单', km: 1.8, progress: 0, route: [[235, 554], [354, 383]],
  },
  {
    id: 1035, shop: '南巷小厨', item: '番茄炒蛋', address: '金桂里 8 号楼', due: '13:15',
    stage: '待接单', km: 2.2, progress: 0, route: [[813, 406], [280, 400]],
  },
]

export function createOrder(input: {
  id: number; shop: string; address: string; item: string; due: string
}): Order {
  const from = shops.find(shop => shop.name === input.shop) ?? shops[0]
  const to = addresses.find(address => address.name === input.address) ?? addresses[0]
  const route: Point[] = [from.point, to.point]
  const px = Math.hypot(to.point[0] - from.point[0], to.point[1] - from.point[1])
  return { ...input, stage: '待接单', progress: 0, route, km: Math.round(px / 90) / 10 }
}

export function assignByRules(source: Order[]) {
  const pending = source.filter(order => order.stage === '待派单')
    .sort((a, b) => a.due.localeCompare(b.due) || a.id - b.id)
  if (!pending.length) {
    return { orders: source, notes: ['没有待派订单。待接单要先由商家填写出餐时间并接单。'] }
  }
  const load = new Map(riders.map(rider => [
    rider.name, source.filter(order => order.rider === rider.name && isDeliveringStage(order.stage)).length,
  ]))
  const chosen = new Map<number, { rider: string; note: string }>()
  for (const order of pending) {
    const ranked = riders.map(rider => ({
      rider,
      load: load.get(rider.name) ?? 0,
      distance: Math.hypot(rider.anchor[0] - order.route[0][0], rider.anchor[1] - order.route[0][1]),
    })).sort((a, b) => a.load - b.load || a.distance - b.distance)
    const pick = ranked[0]
    const tied = ranked.filter(item => item.load === pick.load).length > 1
    chosen.set(order.id, {
      rider: pick.rider.name,
      note: `#${orderLabel(order)} 要求 ${order.due} 前送达，派给${pick.rider.name}（${tied ? '在手单相同，离取餐点更近' : '在手单更少'}）`,
    })
    load.set(pick.rider.name, pick.load + 1)
  }
  return {
    notes: [...chosen.values()].map(item => item.note),
    orders: source.map(order => {
      const pick = chosen.get(order.id)
      return pick ? { ...order, rider: pick.rider, stage: '配送中' as const, progress: 0.08 } : order
    }),
  }
}

/** 本地仿真：贪心基线（忽略负载，只比取餐距离）。 */
export function assignByGreedy(source: Order[]) {
  const pending = source.filter(order => order.stage === '待派单')
    .sort((a, b) => a.due.localeCompare(b.due) || a.id - b.id)
  if (!pending.length) {
    return { orders: source, notes: ['没有待派订单。'] }
  }
  const chosen = new Map<number, { rider: string; note: string }>()
  for (const order of pending) {
    const pick = [...riders].sort((a, b) => {
      const da = Math.hypot(a.anchor[0] - order.route[0][0], a.anchor[1] - order.route[0][1])
      const db = Math.hypot(b.anchor[0] - order.route[0][0], b.anchor[1] - order.route[0][1])
      return da - db || a.name.localeCompare(b.name)
    })[0]
    chosen.set(order.id, {
      rider: pick.name,
      note: `#${orderLabel(order)} 要求 ${order.due} 前送达，贪心派给距取餐点最近的${pick.name}`,
    })
  }
  return {
    notes: [...chosen.values()].map(item => item.note),
    orders: source.map(order => {
      const pick = chosen.get(order.id)
      return pick ? { ...order, rider: pick.rider, stage: '配送中' as const, progress: 0.08 } : order
    }),
  }
}

/**配送类状态（取餐中/配送中）统称，供筛选、指标与地图判定。 */
export function isDeliveringStage(stage: Stage): boolean {
  return stage === '配送中' || stage === '取餐中'
}

export function stageClass(stage: Stage) {
  return stage === '配送中'
    ? 'en-route'
    : stage === '取餐中'
      ? 'picking'
      : stage === '已送达'
        ? 'done'
        : stage === '待接单'
          ? 'incoming'
          : 'waiting'
}

export function pointAlong(route: Point[], progress: number): Point {
  const lengths = route.slice(1).map(([x, y], i) => Math.hypot(x - route[i][0], y - route[i][1]))
  let remaining = progress * lengths.reduce((a, b) => a + b, 0)
  for (const [i, length] of lengths.entries()) {
    if (remaining <= length) {
      const [x, y] = route[i]
      const [nextX, nextY] = route[i + 1]
      return [x + (nextX - x) * remaining / length, y + (nextY - y) * remaining / length]
    }
    remaining -= length
  }
  return route[route.length - 1]
}
