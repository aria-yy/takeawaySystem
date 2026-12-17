/** FastAPI 响应形状（与 backend schemas 对齐）。 */

export type ApiOrderStatus =
  | 'pending_accept'
  | 'pending_dispatch'
  | 'delivering'
  | 'delivered'
  | 'cancelled'

export type ApiRiderStatus = 'idle' | 'delivering' | 'offline'

export type ApiOrder = {
  id: number
  order_no: string
  status: ApiOrderStatus
  merchant_id: number | null
  rider_id: number | null
  merchant_name: string | null
  rider_name: string | null
  items_summary: string
  pickup_address: string
  dropoff_address: string
  required_delivery_at: string | null
  estimated_prep_minutes: number | null
  pickup_x: number | null
  pickup_y: number | null
  dropoff_x: number | null
  dropoff_y: number | null
  route_points: number[][] | null
  progress: number
  eta_at: string | null
  distance_km: number
  created_at: string
}

export type ApiMerchant = {
  id: number
  name: string
  address: string
  grid_x: number | null
  grid_y: number | null
}

export type ApiRider = {
  id: number
  name: string
  status: ApiRiderStatus
  grid_x: number | null
  grid_y: number | null
}

export type ApiOrderCreate = {
  order_no?: string
  merchant_id?: number
  items_summary: string
  pickup_address?: string
  dropoff_address: string
  required_delivery_at?: string
  pickup_x?: number
  pickup_y?: number
  dropoff_x?: number
  dropoff_y?: number
  route_points?: number[][]
}

export type DispatchStrategy = 'rules_fallback' | 'greedy' | 'genetic'

export type DispatchRunResult = {
  message: string
  strategy: string
  assigned: number
  notes: string[]
}

/**
 * 仿真地图快照（Stream C）。
 * TODO: 后端 `/api/simulation/*` 落地后与 schema 对齐；当前为前端探测用形状。
 */
export type SimulationMapState = {
  width: number
  height: number
  cell_size?: number
  seed?: number | string
  riders?: Array<{ id: number; name: string; grid_x: number; grid_y: number }>
  merchants?: Array<{ id: number; name: string; grid_x: number; grid_y: number }>
  orders?: Array<{ id: number; pickup: number[]; dropoff: number[]; progress?: number }>
}

/** 策略对比接口（若后端提供）；否则前端干跑。 */
export type DispatchCompareResult = {
  strategies: Array<{
    strategy: string
    assigned: number
    late_count?: number
    overtime_rate?: number
    total_distance_km?: number
    total_duration_minutes?: number
    notes?: string[]
  }>
}
