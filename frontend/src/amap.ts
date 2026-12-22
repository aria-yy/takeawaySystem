/**
 * 高德 JS API 2.0 动态加载器。
 *
 * Key 通过 Vite 环境变量注入（frontend/.env.local）：
 *   VITE_AMAP_KEY=你的 Web端(JS API) key
 *   VITE_AMAP_SECURITY_CODE=对应的安全密钥 jscode
 * 未配置或加载失败时返回 null，调用方降级为网格示意模式（路演离线兜底）。
 *
 * 声明仅覆盖本页用到的能力；完整类型可换 @amap/amap-jsapi-types。
 */

export type AMapNS = any

declare global {
  interface Window {
    AMap?: AMapNS
    _AMapSecurityConfig?: { securityJsCode: string }
  }
}

const AMAP_VERSION = '2.0'
const SCRIPT_ID = 'amap-jsapi-script'

let loader: Promise<AMapNS | null> | null = null

export function amapKey(): string {
  return (import.meta.env.VITE_AMAP_KEY as string | undefined) ?? ''
}

export function amapSecurityCode(): string {
  return (import.meta.env.VITE_AMAP_SECURITY_CODE as string | undefined) ?? ''
}

export function loadAMap(): Promise<AMapNS | null> {
  if (loader) return loader
  loader = doLoad().catch(() => null)
  return loader
}

async function doLoad(): Promise<AMapNS | null> {
  const key = amapKey()
  if (!key) return null
  if (window.AMap) return window.AMap
  const security = amapSecurityCode()
  if (security) {
    window._AMapSecurityConfig = { securityJsCode: security }
  }
  await new Promise<void>((resolve, reject) => {
    const existing = document.getElementById(SCRIPT_ID) as HTMLScriptElement | null
    if (existing) {
      existing.addEventListener('load', () => resolve())
      existing.addEventListener('error', () => reject(new Error('amap script error')))
      return
    }
    const script = document.createElement('script')
    script.id = SCRIPT_ID
    script.src = `https://webapi.amap.com/maps?v=${AMAP_VERSION}&key=${encodeURIComponent(key)}&plugin=AMap.Scale`
    script.async = true
    script.addEventListener('load', () => resolve())
    script.addEventListener('error', () => reject(new Error('amap script error')))
    document.head.appendChild(script)
  })
  return window.AMap ?? null
}
