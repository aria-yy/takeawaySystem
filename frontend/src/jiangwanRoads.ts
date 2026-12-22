import type { Point } from './scenario'

/** 从 jiangwan.svg 抽出的示意道路，用来把两点直线贴到街上。不重绘底图。 */
const ROAD_PATHS = [
  'M-20 177L161 187 391 208 551 222 754 244 1010 270M-10 600L235 554 326 536 570 500Q711 468 783 511T1030 580M-25 454L280 400 354 383 524 344 702 302 833 272 1010 218M34 -10L161 187 146 276 117 437 88 589 134 810M445 -20L391 208 354 383 326 536 263 830M886 -20L833 272 813 406 793 511 775 598 940 814M543 -20L551 222 524 344 570 500 630 600 681 830',
  'M-20 83L369 124 391 208M-10 248L146 276 374 291M-10 328L131 348 354 383M23 14L191 67 265 56 425 71M222 -10L200 191 171 315 157 425M327 -10L283 198 249 394M63 448L78 338 104 178M-10 682L300 653 462 636 630 600 775 598 1010 650M12 782L283 736 448 670 660 733 825 662 1000 779M178 570L211 800M392 527L368 810M478 510L515 809M551 126L652 169 851 201M584 -10L579 118 637 232 619 320M699 -10L661 164M800 -10L742 133 718 240 702 302 691 410M875 79L1010 145M948 -10L903 367 1000 348M516 349L593 414 780 355M406 401L451 360M833 273L1005 311M855 534L1000 516M721 803L762 597M871 551L1000 727M591 546L766 541M-20 537L222 504',
  'M-20 727Q142 682 218 609T365 549C507 567 555 724 739 709S853 562 900 417 951 131 1030 109',
]

type Node = { x: number; y: number }

const SAMPLE = 14
const JOIN = 16

function tokenize(d: string): string[] {
  return d.match(/[MmLlHhVvCcSsQqTtAaZz]|-?\d*\.?\d+(?:e[-+]?\d+)?/g) ?? []
}

function sampleQuad(a: Point, c: Point, b: Point, step: number): Point[] {
  const approx = Math.hypot(c[0] - a[0], c[1] - a[1]) + Math.hypot(b[0] - c[0], b[1] - c[1])
  const n = Math.max(2, Math.ceil(approx / step))
  const pts: Point[] = []
  for (let i = 1; i <= n; i += 1) {
    const t = i / n
    const u = 1 - t
    pts.push([
      u * u * a[0] + 2 * u * t * c[0] + t * t * b[0],
      u * u * a[1] + 2 * u * t * c[1] + t * t * b[1],
    ])
  }
  return pts
}

function sampleCubic(a: Point, c1: Point, c2: Point, b: Point, step: number): Point[] {
  const approx =
    Math.hypot(c1[0] - a[0], c1[1] - a[1])
    + Math.hypot(c2[0] - c1[0], c2[1] - c1[1])
    + Math.hypot(b[0] - c2[0], b[1] - c2[1])
  const n = Math.max(2, Math.ceil(approx / step))
  const pts: Point[] = []
  for (let i = 1; i <= n; i += 1) {
    const t = i / n
    const u = 1 - t
    pts.push([
      u * u * u * a[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * b[0],
      u * u * u * a[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * b[1],
    ])
  }
  return pts
}

function densify(points: Point[], step: number): Point[] {
  if (points.length < 2) return points
  const out: Point[] = [points[0]]
  for (let i = 1; i < points.length; i += 1) {
    const [x0, y0] = out[out.length - 1]
    const [x1, y1] = points[i]
    const dist = Math.hypot(x1 - x0, y1 - y0)
    const n = Math.max(1, Math.ceil(dist / step))
    for (let k = 1; k <= n; k += 1) {
      out.push([x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n])
    }
  }
  return out
}

function parsePath(d: string): Point[][] {
  const tokens = tokenize(d)
  const lines: Point[][] = []
  let i = 0
  let cx = 0
  let cy = 0
  let startX = 0
  let startY = 0
  let lastC: Point | null = null
  let lastQ: Point | null = null
  let cmd = ''
  let current: Point[] = []

  const num = () => Number(tokens[i++])
  const pushLine = () => {
    if (current.length >= 2) lines.push(densify(current, SAMPLE))
    current = []
  }

  while (i < tokens.length) {
    if (/^[A-Za-z]$/.test(tokens[i])) cmd = tokens[i++]
    const rel = cmd === cmd.toLowerCase()
    const kind = cmd.toUpperCase()
    if (kind === 'M') {
      pushLine()
      const x = num()
      const y = num()
      cx = rel ? cx + x : x
      cy = rel ? cy + y : y
      startX = cx
      startY = cy
      current = [[cx, cy]]
      cmd = rel ? 'l' : 'L'
      lastC = lastQ = null
    } else if (kind === 'L') {
      const x = num()
      const y = num()
      cx = rel ? cx + x : x
      cy = rel ? cy + y : y
      current.push([cx, cy])
      lastC = lastQ = null
    } else if (kind === 'H') {
      const x = num()
      cx = rel ? cx + x : x
      current.push([cx, cy])
      lastC = lastQ = null
    } else if (kind === 'V') {
      const y = num()
      cy = rel ? cy + y : y
      current.push([cx, cy])
      lastC = lastQ = null
    } else if (kind === 'Q') {
      const x1 = num(); const y1 = num(); const x = num(); const y = num()
      const c: Point = [rel ? cx + x1 : x1, rel ? cy + y1 : y1]
      const end: Point = [rel ? cx + x : x, rel ? cy + y : y]
      current.push(...sampleQuad([cx, cy], c, end, SAMPLE))
      cx = end[0]; cy = end[1]
      lastQ = c
      lastC = null
    } else if (kind === 'T') {
      const x = num(); const y = num()
      const reflected: Point = lastQ ? [2 * cx - lastQ[0], 2 * cy - lastQ[1]] : [cx, cy]
      const end: Point = [rel ? cx + x : x, rel ? cy + y : y]
      current.push(...sampleQuad([cx, cy], reflected, end, SAMPLE))
      cx = end[0]; cy = end[1]
      lastQ = reflected
      lastC = null
    } else if (kind === 'C') {
      const x1 = num(); const y1 = num(); const x2 = num(); const y2 = num(); const x = num(); const y = num()
      const c1: Point = [rel ? cx + x1 : x1, rel ? cy + y1 : y1]
      const c2: Point = [rel ? cx + x2 : x2, rel ? cy + y2 : y2]
      const end: Point = [rel ? cx + x : x, rel ? cy + y : y]
      current.push(...sampleCubic([cx, cy], c1, c2, end, SAMPLE))
      cx = end[0]; cy = end[1]
      lastC = c2
      lastQ = null
    } else if (kind === 'S') {
      const x2 = num(); const y2 = num(); const x = num(); const y = num()
      const c1: Point = lastC ? [2 * cx - lastC[0], 2 * cy - lastC[1]] : [cx, cy]
      const c2: Point = [rel ? cx + x2 : x2, rel ? cy + y2 : y2]
      const end: Point = [rel ? cx + x : x, rel ? cy + y : y]
      current.push(...sampleCubic([cx, cy], c1, c2, end, SAMPLE))
      cx = end[0]; cy = end[1]
      lastC = c2
      lastQ = null
    } else if (kind === 'Z') {
      current.push([startX, startY])
      cx = startX
      cy = startY
      lastC = lastQ = null
    } else {
      i += 1
    }
  }
  pushLine()
  return lines
}

function keyOf(x: number, y: number): string {
  return `${Math.round(x)}:${Math.round(y)}`
}

class RoadGraph {
  nodes: Node[] = []
  edges: number[][] = []
  private index = new Map<string, number>()

  id(x: number, y: number): number {
    const key = keyOf(x, y)
    const found = this.index.get(key)
    if (found != null) return found
    const id = this.nodes.length
    this.nodes.push({ x, y })
    this.edges.push([])
    this.index.set(key, id)
    return id
  }

  link(a: number, b: number) {
    if (a === b) return
    if (!this.edges[a].includes(b)) this.edges[a].push(b)
    if (!this.edges[b].includes(a)) this.edges[b].push(a)
  }

  nearest(point: Point): number {
    let best = 0
    let bestD = Infinity
    for (let i = 0; i < this.nodes.length; i += 1) {
      const d = Math.hypot(this.nodes[i].x - point[0], this.nodes[i].y - point[1])
      if (d < bestD) {
        bestD = d
        best = i
      }
    }
    return best
  }
}

function buildGraph(): RoadGraph {
  const graph = new RoadGraph()
  for (const d of ROAD_PATHS) {
    for (const line of parsePath(d)) {
      let prev: number | null = null
      for (const [x, y] of line) {
        const id = graph.id(x, y)
        if (prev != null) graph.link(prev, id)
        prev = id
      }
    }
  }
  for (let i = 0; i < graph.nodes.length; i += 1) {
    for (let j = i + 1; j < graph.nodes.length; j += 1) {
      const d = Math.hypot(graph.nodes[i].x - graph.nodes[j].x, graph.nodes[i].y - graph.nodes[j].y)
      if (d > 0 && d <= JOIN) graph.link(i, j)
    }
  }
  return graph
}

let cached: RoadGraph | null = null

function graph(): RoadGraph {
  if (!cached) cached = buildGraph()
  return cached
}

function astar(start: number, goal: number, g: RoadGraph): number[] {
  const open = new Set<number>([start])
  const came = new Map<number, number>()
  const gScore = new Map<number, number>([[start, 0]])
  const fScore = new Map<number, number>([[start, 0]])
  const h = (id: number) => Math.hypot(g.nodes[id].x - g.nodes[goal].x, g.nodes[id].y - g.nodes[goal].y)

  while (open.size) {
    let current = start
    let best = Infinity
    for (const id of open) {
      const score = fScore.get(id) ?? Infinity
      if (score < best) {
        best = score
        current = id
      }
    }
    if (current === goal) {
      const path = [current]
      while (came.has(path[0])) path.unshift(came.get(path[0])!)
      return path
    }
    open.delete(current)
    for (const next of g.edges[current]) {
      const step = Math.hypot(
        g.nodes[current].x - g.nodes[next].x,
        g.nodes[current].y - g.nodes[next].y,
      )
      const tentative = (gScore.get(current) ?? Infinity) + step
      if (tentative < (gScore.get(next) ?? Infinity)) {
        came.set(next, current)
        gScore.set(next, tentative)
        fScore.set(next, tentative + h(next))
        open.add(next)
      }
    }
  }
  return [start, goal]
}

/** 两点直线改成沿示意图道路的折线；失败时退回原路线。 */
export function routeAlongRoads(from: Point, to: Point): Point[] {
  const g = graph()
  if (!g.nodes.length) return [from, to]
  const start = g.nearest(from)
  const goal = g.nearest(to)
  const ids = astar(start, goal, g)
  const mid = ids.map(id => [g.nodes[id].x, g.nodes[id].y] as Point)
  const route: Point[] = [from]
  for (const point of mid) {
    const last = route[route.length - 1]
    if (Math.hypot(point[0] - last[0], point[1] - last[1]) > 4) route.push(point)
  }
  const last = route[route.length - 1]
  if (Math.hypot(to[0] - last[0], to[1] - last[1]) > 1) route.push(to)
  return route.length >= 2 ? route : [from, to]
}

export function displayRoute(route: Point[]): Point[] {
  if (route.length >= 3) return route
  if (route.length < 2) return route
  return routeAlongRoads(route[0], route[route.length - 1])
}
