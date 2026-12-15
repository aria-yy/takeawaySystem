import type {
  ApiMerchant,
  ApiOrder,
  ApiOrderCreate,
  ApiOrderStatus,
  ApiRider,
  DispatchRunResult,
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

  async runDispatch(strategy = 'rules_fallback'): Promise<DispatchRunResult> {
    return this.request<DispatchRunResult>('/dispatch/run', {
      method: 'POST',
      body: JSON.stringify({ strategy }),
    })
  }

  async health(): Promise<{ status: string }> {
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
