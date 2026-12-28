/** An engine for tests of places: a floor at 0, and boxes for walls and things. It answers the questions of runtime/host.ts. */
import type { Block, host, V3 } from "../runtime/host.js"
import type { Base } from "../runtime/handover.js"
import { axes, inward, meet, outward, within } from "../runtime/flat.js"
import type { Slab } from "../runtime/flat.js"

type Asked = Pick<typeof host, "size" | "floor" | "open" | "way" | "overlaps" | "ray" | "cells">
export interface Boxes extends Asked {
  /** How often each question was asked. */
  readonly count: Record<string, number>
}
const CELL = 0.2, SIDE = 200

const flat = (b: Block): Slab => ({ x: b.at[0], z: b.at[2], hu: b.half[0], hv: b.half[2], turn: b.turn })
const holds = (b: Block, x: number, z: number): boolean => { const [u, v] = inward(axes(b.at[0], b.at[2], b.turn), x, z); return Math.abs(u) <= b.half[0] && Math.abs(v) <= b.half[2] }
const level = (a: Block, b: Block): boolean => Math.abs(a.at[1] - b.at[1]) < a.half[1] + b.half[1] - 0.001

/** `walls` are the boxes of the scene, which can have doorways cut into them. `things` are counted from 0, and nothing stands for one that is gone. */
export function engine(base: Base, walls: readonly Block[], things: readonly (Block | null)[] = [], sizes: Readonly<Record<string, V3>> = {}): Boxes {
  const solid = base.boxes.filter(b => !b.thin).map(b => b.block), count: Record<string, number> = {}
  const tick = (what: string): void => { count[what] = (count[what] ?? 0) + 1 }
  const holesIn = new Map(walls.map(w => [w, base.cuts.filter(c => meet(flat(c), flat(w)))]))
  /** Whether a box cuts into a wall, where a doorway in it can take away what they share. */
  const cuts = (b: Block, w: Block): boolean => {
    if (!level(b, w) || !meet(flat(b), flat(w), 0.0005)) return false
    const holes = holesIn.get(w)!
    if (!holes.length) return true
    const a = axes(b.at[0], b.at[2], b.turn)
    for (let i = -1; i <= 1.001; i += Math.min(1, 0.04 / b.half[0])) for (let k = -1; k <= 1.001; k += Math.min(1, 0.04 / b.half[2])) for (let j = -1; j <= 1.001; j += Math.min(1, 0.1 / b.half[1])) {
      const [x, z] = outward(a, i * b.half[0] * 0.999, k * b.half[2] * 0.999), y = b.at[1] + j * b.half[1] * 0.999
      if (holds(w, x, z) && Math.abs(y - w.at[1]) < w.half[1] && !holes.some(h => holds(h, x, z) && Math.abs(y - h.at[1]) < h.half[1])) return true
    }
    return false
  }
  const scenery = (b: Block): boolean => solid.some(s => level(b, s) && meet(flat(b), flat(s), 0.0005)) || walls.some(w => cuts(b, w))

  // The ground as pkg/crowd/ground.blood has it: cells with something in them or beside them are closed, and small steps from
  // the start reach the others. It ends some meters around what is there.
  const x0 = base.start[0] - SIDE * CELL / 2, z0 = base.start[2] - SIDE * CELL / 2, full = new Uint8Array(SIDE * SIDE), reached = new Uint8Array(SIDE * SIDE), doorway = new Uint8Array(SIDE * SIDE)
  const stands = (b: Block): boolean => b.at[1] + b.half[1] > 0.25 && b.at[1] - b.half[1] < 1.8
  const square = (c: number): Block => ({ at: [x0 + (c % SIDE + 0.5) * CELL, 1, z0 + (Math.floor(c / SIDE) + 0.5) * CELL], half: [CELL / 2, 0.7, CELL / 2], turn: 0 })
  const around = (s: Slab, more: number): number[] => {
    const r = within(axes(x0, z0, 0), s), of = (n: number): number => Math.min(Math.max(Math.floor(n / CELL), 1), SIDE - 2), out: number[] = []
    for (let k = of(r.v0 - more); k <= of(r.v1 + more); k++) for (let i = of(r.u0 - more); i <= of(r.u1 + more); i++) out.push(k * SIDE + i)
    return out
  }
  const all = [...solid, ...walls, ...things.flatMap(b => b ? [b] : [])].filter(stands), ends = [Infinity, -Infinity, Infinity, -Infinity] as [number, number, number, number]
  for (const b of [...all.map(flat), { x: base.start[0], z: base.start[2], hu: 1, hv: 1, turn: 0 }]) { const r = within(axes(x0, z0, 0), b); ends[0] = Math.min(ends[0], r.u0 - 4); ends[1] = Math.max(ends[1], r.u1 + 4); ends[2] = Math.min(ends[2], r.v0 - 4); ends[3] = Math.max(ends[3], r.v1 + 4) }
  for (const b of all) for (const c of around(flat(b), 0)) if (!full[c] && (walls.includes(b) ? cuts(square(c), b) : meet(flat(square(c)), flat(b)))) full[c] = 1
  // In the middle of a doorway a body of 0.24 m is what has to fit.
  const beside = (b: Block, x: number, z: number): boolean => { const [u, v] = inward(axes(b.at[0], b.at[2], b.turn), x, z); return Math.abs(u) <= b.half[0] + 0.24 && Math.abs(v) <= b.half[2] + 0.24 }
  for (const d of base.doorways) for (const c of around(flat(d), 0.5)) {
    const [x, , z] = square(c).at, [u, v] = inward(axes(d.at[0], d.at[2], d.turn), x, z)
    if (Math.abs(u) <= d.half[0] - 0.24 && Math.abs(v) <= d.half[2] + 0.5 && !full[c] && !things.some(b => b && stands(b) && beside(b, x, z))) doorway[c] = 1
  }
  const fits = (c: number): boolean => {
    const u = (c % SIDE + 0.5) * CELL, v = (Math.floor(c / SIDE) + 0.5) * CELL
    if (u < ends[0] || u > ends[1] || v < ends[2] || v > ends[3]) return false
    if (doorway[c]) return true
    return !(full[c] || full[c + 1] || full[c - 1] || full[c + SIDE] || full[c - SIDE] || full[c + SIDE + 1] || full[c + SIDE - 1] || full[c - SIDE + 1] || full[c - SIDE - 1])
  }
  const cell = (x: number, z: number): number => { const i = Math.floor((x - x0) / CELL), k = Math.floor((z - z0) / CELL); return i < 1 || k < 1 || i >= SIDE - 1 || k >= SIDE - 1 ? -1 : k * SIDE + i }
  const queue = [cell(base.start[0] + 0.001, base.start[2] + 0.001)]
  if (fits(queue[0]!)) reached[queue[0]!] = 1; else queue.pop()
  for (let n = 0; n < queue.length; n++) for (const d of [1, -1, SIDE, -SIDE]) {
    const c = queue[n]! + d, i = c % SIDE, k = Math.floor(c / SIDE)
    if (i > 0 && k > 0 && i < SIDE - 1 && k < SIDE - 1 && !reached[c] && fits(c)) { reached[c] = 1; queue.push(c) }
  }
  const open = (x: number, z: number): number | null => { const c = cell(x, z); return c >= 0 && reached[c] ? 0 : null }

  return {
    count,
    cells: () => ({ side: 600, wide: CELL, x: base.start[0] - 300 * CELL, z: base.start[2] - 300 * CELL }),
    size(model) { tick("size"); const s = sizes[model]; return s ? { size: s, middle: [0, s[1] / 2, 0] } : null },
    floor([x, y, z]) {
      tick("floor")
      let best = y >= 0 ? 0 : -Infinity
      for (const b of [...solid, ...walls]) { const top = b.at[1] + b.half[1]; if (top <= y && top > best && holds(b, x, z)) best = top }
      return best === -Infinity ? null : best
    },
    open(x, z) { tick("open"); return open(x, z) },
    way(from, to) { tick("way"); return open(from[0], from[2]) !== null && open(to[0], to[2]) !== null ? [to] : null },
    ray(from, to, past = -1) {
      tick("ray")
      const n = Math.ceil(Math.hypot(to[0] - from[0], to[1] - from[1], to[2] - from[2]) / 0.03)
      for (let i = 1; i <= n; i++) {
        const t = i / n, p: Block = { at: [from[0] + (to[0] - from[0]) * t, from[1] + (to[1] - from[1]) * t, from[2] + (to[2] - from[2]) * t], half: [0.004, 0.004, 0.004], turn: 0 }
        const thing = things.findIndex((b, k) => b && k !== past && level(p, b) && meet(flat(p), flat(b)))
        if (thing >= 0 || scenery(p)) return { share: t, thing }
      }
      return null
    },
    overlaps(b, past = -1) {
      tick("overlaps")
      const out = things.flatMap((t, i) => t && i !== past && level(b, t) && meet(flat(b), flat(t), 0.0005) ? [i] : [])
      return scenery(b) ? [...out, -1] : out
    },
  }
}
