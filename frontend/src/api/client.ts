import type {
  ApiMerchant,
  ApiOrder,
  ApiOrderCreate,
  ApiOrderStatus,
  ApiRider,
  DispatchCompareResult,
  DispatchRunResult,
  DispatchStrategy,
  SimulationMapState,
} from './types'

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

  async acceptOrder(orderId: number, estimatedPrepMinutes: number): Promise<ApiOrder> {
    return this.request<ApiOrder>(`/orders/${orderId}/accept`, {
      method: 'POST',
      body: JSON.stringify({ estimated_prep_minutes: estimatedPrepMinutes }),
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
      body: JSON.stringify({ strategy }),
    })
  }

  /**
   * 策略对比。后端若尚未提供 `/dispatch/compare`，返回 null（由前端干跑兜底）。
   * TODO: Stream A/B 落地 compare/dry-run 后移除此分支。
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
   * 仿真网格快照。优先 Stream C 的 `/simulation/map`，再尝试 `/simulation/status`。
   * 均 404 时返回 null（大屏用本地网格投影）。
   */
  async getSimulationState(): Promise<SimulationMapState | null> {
    for (const path of ['/simulation/map', '/simulation/status', '/simulation/state']) {
      try {
        return await this.request<SimulationMapState>(path)
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) continue
        throw error
      }
    }
    return null
  }

  /**
   * 按种子重置/灌入仿真场景（Stream C `POST /api/simulation/seed`）。
   */
  async seedSimulation(seed?: number | string): Promise<SimulationMapState | null> {
    try {
      return await this.request<SimulationMapState>('/simulation/seed', {
        method: 'POST',
        body: JSON.stringify(seed == null ? {} : { seed }),
      })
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
