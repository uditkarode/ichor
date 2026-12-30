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
  /** Whether something is seen by the eyes of a character, or by those of the player from any other place, light aside. */
  canSee(from: Somewhere, to: Somewhere): boolean
  /** Where one more thing would go, for a kind or a size, or a refusal that tells why it does not fit. */
  fits(what: string | V3, where: WhereFacts): Placed | Refusal
}

const WALK = 1.6
const REACH = 2

/** What changes while a place runs: its things as they are now, the spots, and the kinds with their sizes. */
export interface Now {
  things(): Readonly<Record<string, Placed>>
  spots(): Readonly<Record<string, V3>>
  kinds(): KindsFacts
  /** How the engine counts a thing, or -1. */
  number(name: string): number
  /** Meters from the ground to the eyes of the player. */
  eyes(): number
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
  /** Open points of the ground from which something is in reach, the best first. */
  const ground = (what: Somewhere): V3[] => {
    const things = now.things(), p = typeof what === "string" ? things[what] : undefined
    const onFloor = (x: number, z: number): V3[] => { const y = asked.open(x, z); return y === null ? [] : [[x, y, z]] }
    if (!p || p.person) { const [x, y, z] = p ? p.at : typeof what === "string" ? free(what) : what; return asked.open(x, z) === null ? [] : [[x, y, z]] }
    let base = p
    while (base.on && things[base.on]) base = things[base.on]!
    // What stands on something is used from the side that its own front looks to, over the edge of that.
    const x = axes(p.block.at[0], p.block.at[2], p.heading), e = within(x, { x: base.block.at[0], z: base.block.at[2], hu: base.block.half[0], hv: base.block.half[2], turn: base.block.turn })
    const out: V3[] = p.front ? onFloor(p.front[0], p.front[2]) : []
    for (const more of [0.4, 0.8, 1.2, 1.6]) for (const [u, v] of [[0, e.v0 - more], [e.u0 - more, 0], [e.u1 + more, 0], [e.u0, e.v0 - more], [e.u1, e.v0 - more], [0, e.v1 + more]] as const) for (const at of onFloor(...outward(x, u, v))) {
      const flat = Math.hypot(at[0] - p.block.at[0], at[2] - p.block.at[2])
      // Far from what it stands on, the height counts too: a picture over a bed is in reach there and a cup on the floor is not.
      if ((more > 1 ? Math.hypot(flat, at[1] + now.eyes() - p.block.at[1]) : flat) > REACH) continue
      const hit = asked.ray([at[0], at[1] + 1.2, at[2]], p.block.at, -1)
      if (!hit || hit.thing >= 0 || hit.share > 0.99) out.push(at)
    }
    return out
  }
  const way = (from: Somewhere, to: Somewhere): V3[] | null => {
    const a = ground(from)[0]
    if (a) for (const b of ground(to)) {
      const w = asked.way(a, b)
      if (w) return [a, ...w]
    }
    return null
  }
  return {
    at,
    before(what, from) {
      if (!now.things()[what]) return now.spots()[what] ? free(what) : null
      const open = ground(what), t = now.things()[what]!
      // What lies on a counter is used from the side where someone is, and close to it, unless its front was told to look to one.
      if (from && t.on && !t.faces) { const far = (p: V3): number => Math.hypot(p[0] - from[0], p[2] - from[2]) + 2 * Math.hypot(p[0] - t.block.at[0], p[2] - t.block.at[2]); open.sort((a, b) => far(a) - far(b)) }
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
      const [x, y, z] = a && !a.person ? a.block.at : at(from), eye: V3 = [x, y + (a && !a.person ? 0 : a ? now.kinds()[a.kind]!.eyes! : now.eyes()), z]
      const points: V3[] = !b ? [[at(to)[0], at(to)[1] + 1, at(to)[2]]] : [0, 0.8].map((h): V3 => [b.block.at[0], b.block.at[1] + h * b.block.half[1], b.block.at[2]])
      const self = typeof from === "string" && a ? now.number(from) : -1, wanted = b && typeof to === "string" ? now.number(to) : -1
      return points.some(p => { const hit = asked.ray(eye, p, self); return !hit || hit.thing >= 0 && hit.thing === wanted || hit.share > 0.99 })
    },
    fits(what, where) {
      const things = now.things(), kind = typeof what === "string" ? what : "thing"
      let n = 2
      while (things[`${kind}_${n}`]) n++
      return settle(level, things, typeof what === "string" ? now.kinds() : { thing: { person: false, model: "", size: what, body: "still", use: false, stands: "floor" } }, asked, `${kind}_${n}`, { put: kind, where }, now.number)
    },
  }
}
