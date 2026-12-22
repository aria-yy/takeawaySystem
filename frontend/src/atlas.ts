import { displayRoute } from './jiangwanRoads'
import type { Order, Point } from './scenario'

/** 与后端 OrderMapper 一致：约 260 示意像素 = 1 km。种子 #1033 五点路线约为 2.3 km。 */
export const PX_PER_KM = 260

export function polylineKm(route: Point[]): number {
  if (route.length < 2) return 0
  let total = 0
  for (let i = 1; i < route.length; i += 1) {
    total += Math.hypot(route[i][0] - route[i - 1][0], route[i][1] - route[i - 1][1])
  }
  return Math.round((total / PX_PER_KM) * 10) / 10
}

/** 地图绘制与距离共用同一条路线：已有沿街折线则保留，两点直线则贴路。 */
export function withAtlasRoute(order: Order): Order {
  const route = displayRoute(order.route)
  return { ...order, route, km: polylineKm(route) }
}
