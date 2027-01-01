/** The boxes around the solid parts of a model that the game makes itself, for placing things between them. */
import type { V3 } from "./host.js"

export interface Solid { readonly size: V3; readonly middle: V3 }
type P2 = readonly [number, number]
type P3 = readonly [number, number, number]
/** The fields of `Part` in ichor.d.ts that say which shape it is. */
interface PartFacts {
  readonly box?: P3; readonly ball?: number | P3; readonly cylinder?: P2; readonly lathe?: readonly P2[]; readonly tube?: readonly P3[]; readonly radius?: number | readonly number[]
  readonly ring?: P2; readonly outline?: readonly P2[]; readonly holes?: readonly (readonly P2[])[]; readonly depth?: number; readonly parts?: readonly PartFacts[]
  readonly geometry?: { positions: readonly P3[] }
  readonly at?: P3; readonly turn?: P3
}
type Move = (p: P3) => V3

const DEGREES = Math.PI / 180

/** From the space of a part to that of the model: turned around z, then x, then y, clockwise from above, and moved. */
function placed(at: P3 = [0, 0, 0], turn: P3 = [0, 0, 0]): Move {
  const [a, b, c] = [-turn[0] * DEGREES, turn[1] * DEGREES, turn[2] * DEGREES]
  return ([x, y, z]) => {
    const x1 = x * Math.cos(c) - y * Math.sin(c), y1 = x * Math.sin(c) + y * Math.cos(c)
    const y2 = y1 * Math.cos(b) - z * Math.sin(b), z2 = y1 * Math.sin(b) + z * Math.cos(b)
    return [x1 * Math.cos(a) + z2 * Math.sin(a) + at[0], y2 + at[1], z2 * Math.cos(a) - x1 * Math.sin(a) + at[2]]
  }
}
const ends = (line: readonly P2[]): [low: P2, high: P2] => [[Math.min(...line.map(p => p[0])), Math.min(...line.map(p => p[1]))], [Math.max(...line.map(p => p[0])), Math.max(...line.map(p => p[1]))]]

/** The boxes that a shape fills in its own space, each from its lowest to its highest corner. */
function boxesOf(p: PartFacts): [P3, P3][] {
  const round = (r: number, y0: number, y1: number): [P3, P3][] => [[[-r, y0, -r], [r, y1, r]]]
  if (p.geometry) {
    const low: V3 = [Infinity, Infinity, Infinity], high: V3 = [-Infinity, -Infinity, -Infinity]
    for (const point of p.geometry.positions) for (let i = 0; i < 3; i++) {
      low[i] = Math.min(low[i]!, point[i]!)
      high[i] = Math.max(high[i]!, point[i]!)
    }
    return [[low, high]]
  }
  if (p.box) return [[[-p.box[0] / 2, 0, -p.box[2] / 2], [p.box[0] / 2, p.box[1], p.box[2] / 2]]]
  if (p.ball !== undefined) { const [w, h, d] = typeof p.ball === "number" ? [2 * p.ball, 2 * p.ball, 2 * p.ball] : p.ball; return [[[-w / 2, 0, -d / 2], [w / 2, h, d / 2]]] }
  if (p.cylinder) return round(p.cylinder[0], 0, p.cylinder[1])
  if (p.ring) return round(p.ring[0] + p.ring[1], 0, 2 * p.ring[1])
  if (p.lathe?.length) { const [low, high] = ends(p.lathe); return round(high[0], low[1], high[1]) }
  // A bent bar leaves the middle between its ends free, so each piece counts by itself.
  if (p.tube) return p.tube.slice(1).map((q, i) => { const o = p.tube![i]!, r = typeof p.radius === "number" ? p.radius : Math.max(...p.radius ?? [0.01]); return [[Math.min(o[0], q[0]) - r, Math.min(o[1], q[1]) - r, Math.min(o[2], q[2]) - r], [Math.max(o[0], q[0]) + r, Math.max(o[1], q[1]) + r, Math.max(o[2], q[2]) + r]] })
  if (p.outline?.length) {
    // A wall with holes falls into what is beside, below and above each of them.
    const [low, high] = ends(p.outline), holes = (p.holes ?? []).filter(h => h.length).map(ends), z = (p.depth ?? 0.01) / 2, out: [P3, P3][] = []
    const xs = [...new Set([low[0], ...holes.flatMap(h => [h[0][0], h[1][0]]), high[0]])].filter(x => x >= low[0] && x <= high[0]).sort((a, b) => a - b)
    for (let i = 1; i < xs.length; i++) {
      const [x0, x1] = [xs[i - 1]!, xs[i]!]
      let y = low[1]
      for (const [a, b] of holes.filter(h => h[0][0] < x1 - 1e-6 && h[1][0] > x0 + 1e-6).sort((a, b) => a[0][1] - b[0][1])) { if (a[1] > y + 1e-6) out.push([[x0, y, -z], [x1, a[1], z]]); y = Math.max(y, b[1]) }
      if (high[1] > y + 1e-6) out.push([[x0, y, -z], [x1, high[1], z]])
    }
    return out
  }
  return []
}

/** The solid parts of a model within its size: what sticks out of that is only seen. */
export function solidsOf(parts: readonly object[], size: V3): Solid[] {
  const out: Solid[] = []
  const go = (list: readonly PartFacts[], outer: Move): void => {
    for (const p of list) {
      const own = placed(p.at, p.turn), place: Move = q => outer(own(q))
      if (p.parts) { go(p.parts, place); continue }
      for (const [a, b] of boxesOf(p)) {
        const corners = Array.from({ length: 8 }, (_, i) => place([i & 1 ? a[0] : b[0], i & 2 ? a[1] : b[1], i & 4 ? a[2] : b[2]]))
        const low = [0, 1, 2].map(k => Math.max(Math.min(...corners.map(c => c[k]!)), k === 1 ? 0 : -size[k]! / 2)), high = [0, 1, 2].map(k => Math.min(Math.max(...corners.map(c => c[k]!)), k === 1 ? size[1] : size[k]! / 2))
        const long = high.map((h, k) => h - low[k]!)
        if (long.every(l => l > 0.001)) out.push({ size: long as V3, middle: low.map((l, k) => l + long[k]! / 2) as V3 })
      }
    }
  }
  go(parts as readonly PartFacts[], p => [...p])
  return out
}
