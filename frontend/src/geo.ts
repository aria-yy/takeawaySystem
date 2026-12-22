import type { Point } from './scenario'

/**
 * GCJ-02 地理坐标工具。
 *
 * API 模式的订单/骑手/商家坐标均为 (lng, lat)；本地仿真模式仍用 1000×800 网格。
 * 网格降级渲染时用线性投影把福田经纬度映射回 atlas 像素。
 */

export const FUTIAN_BBOX = {
  minLng: 114.015,
  maxLng: 114.125,
  minLat: 22.505,
  maxLat: 22.565,
} as const

export const MAP_W = 1000
export const MAP_H = 800

/** 福田经纬度 → atlas 像素（降级网格用线性投影）。 */
export function lngLatToAtlas(point: Point): Point {
  const [lng, lat] = point
  const x = ((lng - FUTIAN_BBOX.minLng) / (FUTIAN_BBOX.maxLng - FUTIAN_BBOX.minLng)) * MAP_W
  const y = (1 - (lat - FUTIAN_BBOX.minLat) / (FUTIAN_BBOX.maxLat - FUTIAN_BBOX.minLat)) * MAP_H
  return [
    Math.min(MAP_W, Math.max(0, x)),
    Math.min(MAP_H, Math.max(0, y)),
  ]
}

/** 启发式判断坐标数组是否为经纬度（而非 1000×800 网格像素）。 */
export function looksLikeGeo(route: Point[]): boolean {
  if (!route.length) return false
  return route.every(([x, y]) => x >= 110 && x <= 120 && y >= 21 && y <= 24)
}
