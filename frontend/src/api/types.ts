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
  /** Stream A：服务端超时判定 */
  is_overdue?: boolean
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

/** 实验页策略键；发送 API 时仍可用 rules_fallback / genetic 别名。 */
export type DispatchStrategy = 'rules_fallback' | 'greedy' | 'genetic' | 'rules' | 'ga'

export type DispatchAssignment = {
  order_id: number
  rider_id: number
  sequence: number
  reason?: string
  branch?: string
  overdue?: boolean
}

export type DispatchRunResult = {
  message: string
  strategy: string
  assigned: number
  notes: string[]
  applied?: boolean
  trigger?: string | null
  assignments?: DispatchAssignment[]
}

export type AcceptOrderResult = ApiOrder & {
  dispatch_assigned?: number
  dispatch_notes?: string[]
}

/** Stream C `GET /api/simulation/map` */
export type SimulationGridMap = {
  width: number
  height: number
  margin?: number
  px_per_km_step?: number
}

/** Stream C `GET /api/simulation/status` */
export type SimulationStatus = {
  seed?: number | null
  map: SimulationGridMap
  merchant_count: number
  rider_count: number
  order_count: number
  pending_accept: number
  pending_dispatch: number
  delivering: number
}

/**
 * 大屏用的归一化仿真快照（由 status / map 归一得到）。
 */
export type SimulationMapState = {
  width: number
  height: number
  margin?: number
  px_per_km_step?: number
  cell_size?: number
  seed?: number | string | null
  merchant_count?: number
  rider_count?: number
  order_count?: number
  pending_accept?: number
  pending_dispatch?: number
  delivering?: number
  riders?: Array<{ id: number; name: string; grid_x: number; grid_y: number }>
  merchants?: Array<{ id: number; name: string; grid_x: number; grid_y: number }>
  orders?: Array<{ id: number; pickup: number[]; dropoff: number[]; progress?: number }>
}

export type DispatchCompareAssignment = {
  order_id: number
  order_no: string
  rider_id: number
  rider_name: string
  sequence: number
  reason?: string
  branch?: string
  overdue?: boolean
}

/** 策略对比：同一批待派单分别规划，不落库。 */
export type DispatchCompareResult = {
  applied?: boolean
  source?: string
  pending_count?: number
  relationship?: string
  strategies: Array<{
    strategy: string
    ui_key?: string
    name?: string
    explanation?: string
    assigned: number
    late_count?: number
    overtime_rate?: number | null
    total_distance_km?: number | null
    total_duration_minutes?: number | null
    notes?: string[]
    assignments?: DispatchCompareAssignment[]
  }>
}

export type DispatchStatus = {
  pending_accept: number
  pending_dispatch: number
  delivering: number
  last_applied_mode?: string | null
  last_applied_name?: string | null
  auto_dispatch: boolean
  relationship?: string
}

export type DemoResetResult = {
  message: string
  orders: number
  pending_dispatch: number
  merchants: number
  riders: number
}
