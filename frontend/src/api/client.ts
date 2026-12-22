import type {
  AcceptOrderResult,
  ApiMerchant,
  ApiOrder,
  ApiOrderCreate,
  ApiOrderStatus,
  ApiRider,
  DemoResetResult,
  DispatchCompareResult,
  DispatchRunResult,
  DispatchStatus,
  DispatchStrategy,
  SimulationGridMap,
  SimulationMapState,
  SimulationStatus,
} from './types'

function normalizeSimulationState(
  payload: SimulationStatus | SimulationGridMap | SimulationMapState | null | undefined,
): SimulationMapState | null {
  if (!payload || typeof payload !== 'object') return null
  // status：{ seed, map: { width, height, ... }, counts... }
  if ('map' in payload && payload.map && typeof payload.map === 'object') {
    const status = payload as SimulationStatus
    return {
      width: status.map.width,
      height: status.map.height,
      margin: status.map.margin,
      px_per_km_step: status.map.px_per_km_step,
      seed: status.seed ?? null,
      merchant_count: status.merchant_count,
      rider_count: status.rider_count,
      order_count: status.order_count,
      pending_accept: status.pending_accept,
      pending_dispatch: status.pending_dispatch,
      delivering: status.delivering,
    }
  }
  // map 或已扁平化：需要 width/height
  if ('width' in payload && 'height' in payload
    && typeof payload.width === 'number' && typeof payload.height === 'number') {
    return payload as SimulationMapState
  }
  return null
}

export class ApiError extends Error {
  readonly status: number
  readonly detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

/**
 * Takeaway REST 客户端。开发时走 Vite `/api` 代理到 FastAPI。
 */
export class TakeawayApiClient {
  private readonly baseUrl: string

  constructor(baseUrl = '/api') {
    this.baseUrl = baseUrl
  }

  async listOrders(params?: {
    status?: ApiOrderStatus
    merchantId?: number
  }): Promise<ApiOrder[]> {
    const query = new URLSearchParams()
    if (params?.status) query.set('status_filter', params.status)
    if (params?.merchantId != null) query.set('merchant_id', String(params.merchantId))
    const suffix = query.size ? `?${query}` : ''
    return this.request<ApiOrder[]>(`/orders${suffix}`)
  }

  async createOrder(payload: ApiOrderCreate): Promise<ApiOrder> {
    return this.request<ApiOrder>('/orders', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  }

  async acceptOrder(orderId: number, estimatedPrepMinutes: number): Promise<AcceptOrderResult> {
    // 实验流程要求接单后停在待派单，由用户在实验页选择策略。
    return this.request<AcceptOrderResult>(`/orders/${orderId}/accept`, {
      method: 'POST',
      body: JSON.stringify({
        estimated_prep_minutes: estimatedPrepMinutes,
        auto_dispatch: false,
      }),
    })
  }

  async listMerchants(): Promise<ApiMerchant[]> {
    return this.request<ApiMerchant[]>('/merchants')
  }

  async listRiders(): Promise<ApiRider[]> {
    return this.request<ApiRider[]>('/riders')
  }

  async runDispatch(strategy: DispatchStrategy | string = 'rules_fallback'): Promise<DispatchRunResult> {
    return this.request<DispatchRunResult>('/dispatch/run', {
      method: 'POST',
      body: JSON.stringify({ strategy, apply: true }),
    })
  }

  async dispatchStatus(): Promise<DispatchStatus | null> {
    try {
      return await this.request<DispatchStatus>('/dispatch/status')
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null
      throw error
    }
  }

  async resetDemo(confirm = true): Promise<DemoResetResult> {
    return this.request<DemoResetResult>('/demo/reset', {
      method: 'POST',
      body: JSON.stringify({ confirm }),
    })
  }

  /**
   * 策略对比。后端若尚未提供 `/dispatch/compare`，返回 null（由前端干跑兜底）。
   * 可用替代：对 greedy/rules/ga 分别 `POST /dispatch/run`（apply:false）或前端干跑。
   */
  async compareDispatch(): Promise<DispatchCompareResult | null> {
    try {
      return await this.request<DispatchCompareResult>('/dispatch/compare', {
        method: 'POST',
        body: JSON.stringify({}),
      })
    } catch (error) {
      if (error instanceof ApiError && (error.status === 404 || error.status === 405)) {
        return null
      }
      throw error
    }
  }

  /**
   * 仿真快照。优先 Stream C `/simulation/status`（含 seed + 嵌套 map），
   * 再回退 `/simulation/map`（仅网格尺寸）。均 404 时返回 null。
   */
  async getSimulationState(): Promise<SimulationMapState | null> {
    try {
      const status = await this.request<SimulationStatus>('/simulation/status')
      return normalizeSimulationState(status)
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) throw error
    }
    try {
      const map = await this.request<SimulationGridMap>('/simulation/map')
      return normalizeSimulationState(map)
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null
      throw error
    }
  }

  /**
   * 按种子重置/灌入仿真场景（Stream C `POST /api/simulation/seed`）。
   */
  async seedSimulation(seed?: number | string): Promise<SimulationMapState | null> {
    try {
      const result = await this.request<{ status?: SimulationStatus } & SimulationMapState>(
        '/simulation/seed',
        {
          method: 'POST',
          body: JSON.stringify(seed == null ? {} : { seed: Number(seed) }),
        },
      )
      if (result.status) return normalizeSimulationState(result.status)
      return normalizeSimulationState(result)
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        return null
      }
      throw error
    }
  }

  async health(): Promise<{ status: string }> {
    // /health 在站点根路径（与 /takeaway/ 静态资源分离）
    const response = await fetch('/health')
    if (!response.ok) {
      throw new ApiError(response.status, '健康检查失败')
    }
    return response.json() as Promise<{ status: string }>
  }

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, {
      ...init,
      headers: {
        Accept: 'application/json',
        ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
        ...init?.headers,
      },
    })
    if (!response.ok) {
      throw new ApiError(response.status, await this.readDetail(response))
    }
    if (response.status === 204) {
      return undefined as T
    }
    return response.json() as Promise<T>
  }

  private async readDetail(response: Response): Promise<string> {
    try {
      const body = await response.json() as { detail?: unknown }
      if (typeof body.detail === 'string') return body.detail
      if (Array.isArray(body.detail)) {
        return body.detail.map(item => JSON.stringify(item)).join('; ')
      }
    } catch {
      /* ignore */
    }
    return `请求失败（${response.status}）`
  }
}

export const apiClient = new TakeawayApiClient()
