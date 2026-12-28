/** What rules, tests and agents can ask about a place that is filled: where things are, who gets where, and who sees what. */
import type { host, V3 } from "./host.js"
import { axes, outward } from "./flat.js"
import { settle } from "./fill.js"
import type { Asked, KindsFacts, Placed } from "./fill.js"
import { areaOf, isIn } from "./areas.js"
import type { Level, WhereFacts } from "./areas.js"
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
  /** Whether something is seen by the eyes of someone who stands somewhere, light aside. */
  canSee(from: Somewhere, to: Somewhere): boolean
  /** Where one more thing would go, for a kind or a size, or a refusal that tells why it does not fit. */
  fits(what: string | V3, where: WhereFacts): Placed | Refusal
}

const EYES = 1.64
const WALK = 1.6
const REACH = 2

/**
 * `now` gives the things as they are at that moment, `spots` those of the filled place, and `number` how the engine counts a
 * thing, or -1.
 */
export function questions(level: Level, spots: Readonly<Record<string, V3>>, now: () => Readonly<Record<string, Placed>>, number: (name: string) => number, kinds: KindsFacts, asked: Asked & Pick<typeof host, "ray">): Questions {
  const at = (what: Somewhere): V3 => {
    if (typeof what !== "string") return what
    const p = now()[what]?.at ?? spots[what]
    if (!p) throw unknown("thing or spot", what, [...Object.keys(now()), ...Object.keys(spots)])
    return p
  }
  /** Points of the ground from which something is in reach, the best first. */
  const ground = (what: Somewhere): V3[] => {
    const things = now(), p = typeof what === "string" ? things[what] : undefined
    if (!p) return [at(what)]
    if (p.person) return [p.at]
    let base = p
    while (base.on && things[base.on]) base = things[base.on]!
    const x = axes(base.block.at[0], base.block.at[2], base.heading), [hu, , hv] = base.block.half, y = base.block.at[1] - base.block.half[1]
    const out: V3[] = p.front ? [p.front] : []
    for (const more of [0.4, 0.8]) for (const [u, v] of [[0, -hv - more], [-hu - more, 0], [hu + more, 0], [0, hv + more]] as const) {
      const [gx, gz] = outward(x, u, v)
      if (Math.hypot(gx - p.block.at[0], gz - p.block.at[2]) <= REACH) out.push([gx, y, gz])
    }
    return out
  }
  const way = (from: Somewhere, to: Somewhere): V3[] | null => {
    for (const a of ground(from)) {
      if (asked.open(a[0], a[2]) === null) continue
      for (const b of ground(to)) {
        const w = asked.open(b[0], b[2]) === null ? null : asked.way(a, b)
        if (w) return [a, ...w]
      }
      return null
    }
    return null
  }
  return {
    at,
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
      const things = now(), a = typeof from === "string" ? things[from] : undefined, b = typeof to === "string" ? things[to] : undefined
      const [x, y, z] = a && !a.person ? a.block.at : at(from), eye: V3 = [x, y + (a && !a.person ? 0 : EYES), z]
      const points: V3[] = !b ? [[at(to)[0], at(to)[1] + 1, at(to)[2]]] : [0, 0.8].map((h): V3 => [b.block.at[0], b.block.at[1] + h * b.block.half[1], b.block.at[2]])
      const self = typeof from === "string" && a ? number(from) : -1, wanted = b && typeof to === "string" ? number(to) : -1
      return points.some(p => { const hit = asked.ray(eye, p, self); return !hit || hit.thing >= 0 && hit.thing === wanted || hit.share > 0.99 })
    },
    fits: (what, where) => typeof what === "string"
      ? settle(level, now(), kinds, asked, `one more ${what}`, { put: what, ...where })
      : settle(level, now(), { thing: { person: false, model: "", size: what, body: "still", use: false } }, asked, "it", { put: "thing", ...where }),
  }
}
