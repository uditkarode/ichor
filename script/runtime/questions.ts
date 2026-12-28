/** What rules, tests and agents can ask about a place that is filled: where things are, who gets where, and who sees what. */
import type { host, V3 } from "./host.js"
import { axes, outward, within } from "./flat.js"
import { settle } from "./fill.js"
import type { Asked, KindsFacts, Placed } from "./fill.js"
import { areaOf, isIn } from "./areas.js"
import type { Layout, WhereFacts } from "./areas.js"
import { Refusal, unknown } from "./refusal.js"

/** A spot, an area for its middle, the name of a thing, or a point. */
export type Somewhere = string | V3
export interface Questions {
  /** The point of a spot, or where a thing is. */
  at(what: Somewhere): V3
  /** The smallest area around a point. */
  areaOf(what: Somewhere): string | null
  isIn(what: Somewhere, area: string): boolean
  /** Nothing when there is no way. */
  secondsToWalk(from: Somewhere, to: Somewhere, speed?: number): number | null
  /** Whether someone can walk from one to where they have the other in reach. */
  canReach(from: Somewhere, to: Somewhere): boolean
  /** Where someone stands who uses a thing or comes to a spot, on a side that can be reached from a point. */
  before(what: string, from?: V3): V3 | null
  /** Whether something is seen by the eyes of someone who stands somewhere, light aside. */
  canSee(from: Somewhere, to: Somewhere): boolean
  /** Where one more thing would go, for a kind or a size, or a refusal that tells why it does not fit. */
  fits(what: string | V3, where: WhereFacts): Placed | Refusal
}

const EYES = 1.64
const WALK = 1.6
const REACH = 2

/** What changes while a place runs: its things as they are now, the spots, and the kinds with their sizes. */
export interface Now {
  things(): Readonly<Record<string, Placed>>
  spots(): Readonly<Record<string, V3>>
  kinds(): KindsFacts
  /** How the engine counts a thing, or -1. */
  number(name: string): number
}

export function questions(level: Layout, now: Now, asked: Asked & Pick<typeof host, "ray">): Questions {
  const at = (what: Somewhere): V3 => {
    if (typeof what !== "string") return what
    const p = now.things()[what]?.at ?? now.spots()[what]
    if (!p) throw unknown("thing or spot", what, [...Object.keys(now.things()), ...Object.keys(now.spots())])
    return p
  }
  /** A spot, or the free place nearest to it in its area where something stands on it. */
  const free = (spot: string): V3 => {
    const p = at(spot), area = spot.split(".")[0]!
    if (asked.open(p[0], p[2]) !== null) return p
    for (const far of [0.4, 0.8, 1.2, 1.6, 2]) for (let k = 0; k < 12; k++) {
      const q: V3 = [p[0] + Math.sin(k * Math.PI / 6) * far, p[1], p[2] - Math.cos(k * Math.PI / 6) * far]
      if (asked.open(q[0], q[2]) !== null && (!level.areas[area] || isIn(level, [q[0], q[1] + 0.1, q[2]], area))) return q
    }
    return p
  }
  /** Points of the ground from which something is in reach, the best first. */
  const ground = (what: Somewhere): V3[] => {
    const things = now.things(), p = typeof what === "string" ? things[what] : undefined
    if (!p) return [typeof what === "string" ? free(what) : what]
    if (p.person) return [p.at]
    let base = p
    while (base.on && things[base.on]) base = things[base.on]!
    // What stands on something is used from the side that its own front looks to, over the edge of that.
    const x = axes(p.block.at[0], p.block.at[2], p.heading), e = within(x, { x: base.block.at[0], z: base.block.at[2], hu: base.block.half[0], hv: base.block.half[2], turn: base.block.turn }), y = base.block.at[1] - base.block.half[1]
    const out: V3[] = p.front ? [p.front] : []
    for (const more of [0.4, 0.8]) for (const [u, v] of [[0, e.v0 - more], [e.u0 - more, 0], [e.u1 + more, 0], [e.u0, e.v0 - more], [e.u1, e.v0 - more], [0, e.v1 + more]] as const) {
      const [gx, gz] = outward(x, u, v)
      if (Math.hypot(gx - p.block.at[0], gz - p.block.at[2]) > REACH) continue
      const hit = asked.ray([gx, y + 1.2, gz], p.block.at, -1)
      if (!hit || hit.thing >= 0 || hit.share > 0.99) out.push([gx, y, gz])
    }
    return out
  }
  const way = (from: Somewhere, to: Somewhere): V3[] | null => {
    const a = ground(from).find(p => asked.open(p[0], p[2]) !== null)
    if (a) for (const b of ground(to)) {
      const w = asked.open(b[0], b[2]) === null ? null : asked.way(a, b)
      if (w) return [a, ...w]
    }
    return null
  }
  return {
    at,
    before(what, from) {
      if (!now.things()[what]) return now.spots()[what] ? free(what) : null
      const open = ground(what).filter(p => asked.open(p[0], p[2]) !== null)
      return (from && open.find(p => asked.way(from, p) !== null)) ?? open[0] ?? null
    },
    areaOf: what => areaOf(level, at(what)),
    isIn: (what, area) => {
      if (!level.areas[area]) throw unknown("area", area, Object.keys(level.areas))
      return isIn(level, at(what), area)
    },
    secondsToWalk(from, to, speed = WALK) {
      const w = way(from, to)
      let far = 0
      for (let i = 1; w && i < w.length; i++) far += Math.hypot(w[i]![0] - w[i - 1]![0], w[i]![2] - w[i - 1]![2])
      return w && far / speed
    },
    canReach: (from, to) => way(from, to) !== null,
    canSee(from, to) {
      const things = now.things(), a = typeof from === "string" ? things[from] : undefined, b = typeof to === "string" ? things[to] : undefined
      const [x, y, z] = a && !a.person ? a.block.at : at(from), eye: V3 = [x, y + (a && !a.person ? 0 : EYES), z]
      const points: V3[] = !b ? [[at(to)[0], at(to)[1] + 1, at(to)[2]]] : [0, 0.8].map((h): V3 => [b.block.at[0], b.block.at[1] + h * b.block.half[1], b.block.at[2]])
      const self = typeof from === "string" && a ? now.number(from) : -1, wanted = b && typeof to === "string" ? now.number(to) : -1
      return points.some(p => { const hit = asked.ray(eye, p, self); return !hit || hit.thing >= 0 && hit.thing === wanted || hit.share > 0.99 })
    },
    fits(what, where) {
      const things = now.things(), kind = typeof what === "string" ? what : "thing"
      let n = 2
      while (things[`${kind}_${n}`]) n++
      return settle(level, things, typeof what === "string" ? now.kinds() : { thing: { person: false, model: "", size: what, body: "still", use: false } }, asked, `${kind}_${n}`, { put: kind, where }, now.number)
    },
  }
}
