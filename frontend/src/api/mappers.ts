import type { Order, Point, Rider, Stage } from '../scenario'
import type { ApiOrder, ApiOrderStatus, ApiRider } from './types'

const statusToStage: Record<ApiOrderStatus, Stage | null> = {
  pending_accept: '待接单',
  pending_dispatch: '待派单',
  delivering: '取餐中',
  picked_up: '配送中',
  delivered: '已送达',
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
    order.pickup_lng != null && order.pickup_lat != null
    && order.dropoff_lng != null && order.dropoff_lat != null
  ) {
    return [[order.pickup_lng, order.pickup_lat], [order.dropoff_lng, order.dropoff_lat]]
  }
  // 缺省落在福田中心附近（GCJ-02）
  return [[114.070, 22.535], [114.075, 22.539]]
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
    pickupEta: clock(order.pickup_eta_at),
    // 优先展示高德真实路网路程（比折线 Haversine 估算更准）
    km: order.real_distance_km ?? order.distance_km ?? 0,
    realDuration: order.real_duration_minutes ?? null,
    route: asRoute(order),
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
    anchor: [rider.lng ?? 114.070, rider.lat ?? 22.535],
    status: rider.status,
  }
}
