/** FastAPI 响应形状（与 backend schemas 对齐）。 */

export type ApiOrderStatus =
  | 'pending_accept'
  | 'pending_dispatch'
  | 'delivering'
  | 'picked_up'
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
  pickup_lng: number | null
  pickup_lat: number | null
  dropoff_lng: number | null
  dropoff_lat: number | null
  route_points: number[][] | null
  progress: number
  eta_at: string | null
  pickup_eta_at: string | null
  distance_km: number
  /** 高德真实路网的路程/耗时（直线降级或未派单时为空） */
  real_distance_km?: number | null
  real_duration_minutes?: number | null
  /** Stream A：服务端超时判定 */
  is_overdue?: boolean
  created_at: string
}

export type ApiMerchant = {
  id: number
  name: string
  address: string
  lng: number | null
  lat: number | null
}

export type ApiRider = {
  id: number
  name: string
  status: ApiRiderStatus
  lng: number | null
  lat: number | null
}

export type ApiOrderCreate = {
  order_no?: string
  merchant_id?: number
  items_summary: string
  pickup_address?: string
  dropoff_address: string
  required_delivery_at?: string
  pickup_lng?: number
  pickup_lat?: number
  dropoff_lng?: number
  dropoff_lat?: number
  route_points?: number[][]
}

/** 实验页策略键；发送 API 时仍可用 rules_fallback / genetic 别名。 */
export type DispatchStrategy = 'rules_fallback' | 'greedy' | 'genetic' | 'rules' | 'ga'

export type DispatchRunResult = {
  message: string
  strategy: string
  assigned: number
  notes: string[]
  applied?: boolean
  trigger?: string | null
  /** 仅 ga 模式返回：遗传求解收敛统计 */
  agent_stats?: {
    generations_run?: number
    evaluations?: number
    best_score?: number
    initial_best_score?: number
    improvement_pct?: number
    score_history?: number[]
    wall_ms?: number
    improved_by_local_search?: boolean
    mutation_boosts?: number
    warm_started?: boolean
    stop_reason?: string
  } | null
}

/** Stream C `GET /api/simulation/map`：仿真地理包围盒（GCJ-02） */
export type SimulationGeoFrame = {
  min_lng: number
  max_lng: number
  min_lat: number
  max_lat: number
}

/** Stream C `GET /api/simulation/status` */
export type SimulationStatus = {
  seed?: number | null
  map: SimulationGeoFrame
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
  map?: SimulationGeoFrame
  seed?: number | string | null
  merchant_count?: number
  rider_count?: number
  order_count?: number
  pending_accept?: number
  pending_dispatch?: number
  delivering?: number
  riders?: Array<{ id: number; name: string; lng: number; lat: number }>
  merchants?: Array<{ id: number; name: string; lng: number; lat: number }>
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
