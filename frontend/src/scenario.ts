export type Point = [number, number]

// A single simulated snapshot. Route coordinates share the atlas's 1000 × 800 viewBox.
export type Order = {
  id: number
  shop: string
  address: string
  due: string
  rider?: string
  eta?: string
  km: number
  route: Point[]
  progress: number
}

export const orders: Order[] = [
  {
    id: 1028, shop: '小满饭堂（滨江店）', address: '云栖花园 3 栋', due: '12:45',
    rider: '陈宇', eta: '12:39', km: 2.6, progress: 0.48,
    route: [[235, 554], [326, 536], [354, 383], [524, 344], [551, 222], [754, 244]],
  },
  {
    id: 1029, shop: '山野咖啡（湖滨店）', address: '时代中心 A 座', due: '12:48',
    km: 1.9, progress: 0,
    route: [[283, 198], [551, 222], [524, 344], [702, 302]],
  },
  {
    id: 1030, shop: '一碗面（长宁路店）', address: '金桂里 8 号楼', due: '12:50',
    rider: '周明远', eta: '12:44', km: 2.1, progress: 0.13,
    route: [[146, 276], [161, 187], [391, 208], [354, 383], [280, 400]],
  },
  {
    id: 1031, shop: '南巷小厨', address: '星河大厦 B 座', due: '12:53',
    rider: '林晓', eta: '12:49', km: 2.4, progress: 0.21,
    route: [[813, 406], [833, 272], [702, 302], [524, 344], [551, 222]],
  },
  {
    id: 1032, shop: '青柠茶事（南岸店）', address: '书香苑东门', due: '12:55',
    km: 1.6, progress: 0,
    route: [[630, 600], [570, 500], [326, 536], [354, 383]],
  },
  {
    id: 1033, shop: '阿福生煎', address: '滨江公寓 2 栋', due: '12:58',
    rider: '李航', eta: '12:53', km: 2.3, progress: 0.31,
    route: [[793, 511], [775, 598], [630, 600], [570, 500], [326, 536]],
  },
]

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
