import { polylineKm } from '../atlas'
import { displayRoute } from '../jiangwanRoads'
import type { Order, Point, Rider, Stage } from '../scenario'
import type { ApiOrder, ApiOrderStatus, ApiRider } from './types'

const statusToStage: Record<ApiOrderStatus, Stage | null> = {
  pending_accept: '待接单',
  pending_dispatch: '待派单',
  delivering: '配送中',
  delivered: null,
  cancelled: null,
}

function clock(iso: string | null | undefined): string | undefined {
  if (!iso) return undefined
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return undefined
  return date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Shanghai',
  })
}

function asRoute(order: ApiOrder): Point[] {
  if (order.route_points && order.route_points.length >= 2) {
    return order.route_points.map(([x, y]) => [x, y] as Point)
  }
  if (
    order.pickup_x != null && order.pickup_y != null
    && order.dropoff_x != null && order.dropoff_y != null
  ) {
    return [[order.pickup_x, order.pickup_y], [order.dropoff_x, order.dropoff_y]]
  }
  return [[500, 400], [520, 420]]
}

function atlasRoute(order: ApiOrder): Point[] {
  return displayRoute(asRoute(order))
}

/** API 订单 → 工作台 Order（含地图示意字段）。 */
export function mapApiOrder(order: ApiOrder): Order | null {
  const stage = statusToStage[order.status]
  if (!stage) return null
  return {
    id: order.id,
    orderNo: order.order_no,
    shop: order.merchant_name || order.pickup_address || '未知商家',
    item: order.items_summary || '餐品',
    address: order.dropoff_address || '未知地址',
    due: clock(order.required_delivery_at) ?? '—',
    stage,
    prep: order.estimated_prep_minutes ?? undefined,
    rider: order.rider_name ?? undefined,
    eta: clock(order.eta_at),
    km: polylineKm(atlasRoute(order)),
    route: atlasRoute(order),
    progress: order.progress ?? 0,
    merchantId: order.merchant_id ?? undefined,
    riderId: order.rider_id ?? undefined,
    overdue: order.is_overdue ?? undefined,
  }
}

export function mapApiOrders(orders: ApiOrder[]): Order[] {
  return orders.flatMap(order => {
    const mapped = mapApiOrder(order)
    return mapped ? [mapped] : []
  })
}

export function mapApiRider(rider: ApiRider): Rider {
  return {
    id: rider.id,
    name: rider.name,
    anchor: [rider.grid_x ?? 500, rider.grid_y ?? 400],
    status: rider.status,
  }
}
