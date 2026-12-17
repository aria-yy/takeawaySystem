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

export type DispatchRunResult = {
  message: string
  strategy: string
  assigned: number
  notes: string[]
}
