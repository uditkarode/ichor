/**
 * The open ground that a place declares: hills, water, ways and plants. It checks what the place says, hands it to the engine in
 * its words (`LandDef` in pkg/scene/land.blood), and gives each feature an area with spots.
 */
import type { SceneArea } from "./areas.js"
import type { LandMade, LandShapeMade, PlantsMade } from "./handover.js"
import { Refusal, unknown } from "./refusal.js"

type Point = readonly [x: number, z: number]
export interface FeatureFacts {
  readonly is: string
  readonly at?: Point
  readonly along?: readonly Point[]
  readonly wide?: number
  readonly high?: number
  readonly deep?: number
  readonly soft?: number
  readonly height?: number
  readonly of?: string
  readonly side?: string
  readonly from?: number
}
export interface PlantFacts {
  readonly grow: string
  readonly in?: string | readonly string[]
  readonly from?: Point
  readonly to?: Point
  readonly every?: number
  readonly size?: readonly [least: number, most: number]
  readonly away_from?: Readonly<Record<string, number>>
  readonly groups?: number
  readonly dense?: boolean
  readonly color?: string
}
export interface LandFacts {
  readonly size: number
  readonly ground?: string
  readonly rough?: number
  readonly seed?: number
  readonly beyond?: string
  readonly snow?: number
  readonly height?: (x: number, z: number) => number
  readonly features?: Readonly<Record<string, FeatureFacts>>
  readonly plants?: Readonly<Record<string, PlantFacts>>
}

/** What the engine tells about a point of the land: the height of the ground, that of the water there or nothing, how far its shore is, below 0 in the water, and the place among the shapes of the land of the one that it belongs to. */
export interface GroundAt { readonly y: number; readonly water: number | null; readonly shore: number; readonly whose: number | null }
export interface AskLand {
  /** Hands over a land. All that `at` tells is about the last one. */
  begin(land: LandMade): void
  at(x: number, z: number): GroundAt
}

/** What an area is whose floor is the ground of a land. */
export interface Uneven {
  /** The height of the ground, or of the bottom below water. */
  height(x: number, z: number): number
  /** Whether a point belongs to it: its feature, and for water the part that is wet. */
  holds(x: number, z: number, y?: number): boolean
  /** The height of its water. */
  readonly water: number | null
  /** What it is, the line that it goes along and half its width, for the plan. The whole land has none. */
  readonly along?: { readonly is: string; readonly line: readonly Point[]; readonly half: number }
}

const GROUNDS = ["grass", "soil", "rock", "sand", "snow", "gravel", "forest", "pebbles"] as const
const BEYOND = ["hills", "mountains", "flat", "sea"] as const
const SIDES = ["north", "east", "south", "west"] as const
/** Meters between two plants of a kind when a rule leaves `every` out. Those with zero are thick enough to walk through. */
const EVERY: Readonly<Record<string, number>> = { grass: 0.3, tall_grass: 0.4, flowers: 1.1, clover: 0.9, fern: 1.6, reeds: 0.45, bush: 7, oak: 13, birch: 8, pine: 8, spruce: 7, rocks: 9, boulders: 22, stones: 2.4 }
const TREES = ["oak", "birch", "pine", "spruce"]

interface Kind {
  readonly line: boolean
  readonly wide: number
  readonly soft: number
  readonly made: string
  readonly of: string
  /** What tells its height, and how much that is when it is left out. */
  readonly tall?: readonly ["high" | "deep", number]
  readonly spots?: readonly string[]
  readonly needs: string
}
const LINE = ["start", "end"] as const
export const FEATURES: Readonly<Record<string, Kind>> = {
  hill: { line: false, wide: 60, soft: 0, made: "hill", of: "", tall: ["high", 8], needs: "at: [20, -30], wide: 60, high: 8" },
  valley: { line: true, wide: 50, soft: 0, made: "hill", of: "", tall: ["deep", 6], spots: LINE, needs: "along: [[-60, 0], [60, 10]], wide: 50, deep: 6" },
  level: { line: false, wide: 12, soft: 6, made: "level", of: "", needs: "at: [0, 0], wide: 12" },
  lake: { line: false, wide: 40, soft: 14, made: "lake", of: "", tall: ["deep", 3], needs: "at: [0, -30], wide: 40, deep: 3" },
  river: { line: true, wide: 7, soft: 9, made: "river", of: "", tall: ["deep", 1.2], spots: LINE, needs: "along: [[-60, 0], [0, 10], [60, 0]], wide: 7, deep: 1.2" },
  sea: { line: false, wide: 40, soft: 16, made: "sea", of: "", tall: ["deep", 14], needs: 'side: "south", from: 40' },
  cliff: { line: true, wide: 60, soft: 0, made: "cliff", of: "", tall: ["high", 10], spots: LINE, needs: 'along: [[-40, -30], [40, -30]], high: 10, side: "north"' },
  path: { line: true, wide: 1.5, soft: 1.4, made: "level", of: "soil", spots: LINE, needs: "along: [[0, 30], [5, 0], [-10, -30]], wide: 1.5" },
  road: { line: true, wide: 4.5, soft: 3, made: "level", of: "gravel", spots: LINE, needs: "along: [[-60, 20], [60, 25]], wide: 4.5" },
  steps: { line: true, wide: 1.8, soft: 0.5, made: "steps", of: "concrete", spots: LINE, needs: "along: [[0, 10], [0, 2]], wide: 1.8" },
  patch: { line: false, wide: 14, soft: 3, made: "cover", of: "sand", needs: 'at: [10, 5], wide: 14, of: "sand"' },
  fence: { line: true, wide: 0.12, soft: 0, made: "fence", of: "pine", tall: ["high", 1.1], spots: LINE, needs: "along: [[-10, 12], [10, 12]]" },
  wall: { line: true, wide: 0.5, soft: 0, made: "wall", of: "stone", tall: ["high", 1.0], spots: LINE, needs: "along: [[-10, 12], [10, 12]]" },
}
const isWet = (is: string): boolean => is === "lake" || is === "river" || is === "sea"
/** Where new rooms can stand. The square in it is level. */
const isLevel = (f: FeatureFacts): boolean => f.is === "level"

/** The spots of each feature beside middle, north, east, south and west, for out/names.d.ts. */
export function landNames(land: LandFacts): Record<string, readonly string[]> {
  const out: Record<string, readonly string[]> = { ground: [] }
  for (const n in land.features) out[n] = FEATURES[land.features[n]!.is]?.spots ?? []
  return out
}

const line = (f: FeatureFacts, k: Kind): readonly Point[] => k.line ? f.along ?? [] : [f.at ?? [0, 0]]
/** How far a point is from a line of points. */
function away(points: readonly Point[], x: number, z: number): number {
  let best = Infinity
  if (points.length === 1) return Math.hypot(x - points[0]![0], z - points[0]![1])
  for (let i = 1; i < points.length; i++) {
    const [ax, az] = points[i - 1]!, [bx, bz] = points[i]!, dx = bx - ax, dz = bz - az
    const t = Math.min(Math.max(((x - ax) * dx + (z - az) * dz) / Math.max(dx * dx + dz * dz, 1e-6), 0), 1)
    best = Math.min(best, Math.hypot(x - ax - dx * t, z - az - dz * t))
  }
  return best
}
/** The same line with points every few meters on the curve that the engine draws through it. */
function curve(p: readonly Point[]): Point[] {
  if (p.length < 2) return [...p]
  const out: Point[] = []
  for (let i = 0; i + 1 < p.length; i++) {
    const b = p[i]!, c = p[i + 1]!, a = p[i - 1] ?? [2 * b[0] - c[0], 2 * b[1] - c[1]], d = p[i + 2] ?? [2 * c[0] - b[0], 2 * c[1] - b[1]]
    const n = Math.max(Math.ceil(Math.hypot(c[0] - b[0], c[1] - b[1]) / 3), 1)
    for (let k = 0; k < n; k++) {
      const t = k / n, at = (j: 0 | 1): number => 0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t * t * t)
      out.push([at(0), at(1)])
    }
  }
  out.push(p[p.length - 1]!)
  return out
}

export interface LandLaid { readonly made: LandMade; readonly areas: Readonly<Record<string, SceneArea>>; readonly refused: readonly Refusal[] }

/** Reads a land and finds the places of its features. `materials` are the names that a fence, a wall or steps can be of. */
export function layLand(land: LandFacts, ask: AskLand, materials: readonly string[]): LandLaid {
  const refused: Refusal[] = [], shapes: LandShapeMade[] = [], plants: PlantsMade[] = [], half = land.size / 2
  const refuse = (at: string, why: string, more: { valid?: readonly string[]; example?: string } = {}): void => { refused.push(new Refusal(why, { at, ...more })) }
  const size = land.size >= 20 && land.size <= 1000 ? land.size : 100
  if (size !== land.size) refuse("land", `a land can't be ${land.size} m wide: from 20 to 1000 m is possible`, { example: "land: { size: 160 }" })
  const ground = land.ground ?? "grass", beyond = land.beyond ?? "hills"
  if (!(GROUNDS as readonly string[]).includes(ground)) refused.push(unknown("ground", ground, GROUNDS, { at: "land" }))
  if (!(BEYOND as readonly string[]).includes(beyond)) refused.push(unknown("beyond", beyond, BEYOND, { at: "land" }))

  const features = land.features ?? {}, lines: Record<string, Point[]> = {}
  for (const name in features) {
    const f = features[name]!, at = `land.features.${name}`, k = Object.hasOwn(FEATURES, f.is) ? FEATURES[f.is]! : null
    if (!k) { refused.push(unknown("feature", f.is, Object.keys(FEATURES), { at })); continue }
    const example = `${name}: { is: "${f.is}", ${k.needs} }`, side = f.side === undefined ? null : SIDES.indexOf(f.side as typeof SIDES[number])
    if (name === "ground") { refuse(at, "ground is the name of the whole land already", { example: `my_${name}: { is: "${f.is}", ${k.needs} }` }); continue }
    if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(name)) { refuse(at, `"${name}" can't be the name of a feature: letters, digits and _ can be in it`); continue }
    if (k.line ? !f.along || f.along.length < 2 : f.is !== "sea" && !f.at) { refuse(at, k.line ? `a ${f.is} goes along two points or more` : `it does not say where the ${f.is} is`, { example }); continue }
    if ((f.is === "sea" || f.is === "cliff") && (side === null || side < 0)) { refuse(at, f.is === "sea" ? "it does not say on which side of the land the sea is" : "it does not say on which side of its line the high ground is", { valid: SIDES.map(s => `side: "${s}"`), example }); continue }
    const built = k.made === "fence" || k.made === "wall" || k.made === "steps"
    if (f.of !== undefined && !built && !(GROUNDS as readonly string[]).includes(f.of)) { refused.push(unknown("ground", f.of, GROUNDS, { at })); continue }
    if (f.of !== undefined && built && !/^#[0-9a-fA-F]{6}$/.test(f.of) && !materials.includes(f.of)) { refused.push(unknown("material", f.of, materials, { at, example: `of: "${k.of}"  or  of: "#c8b89a"` })); continue }
    const wide = f.wide ?? k.wide, tall = (k.tall ? f[k.tall[0]] ?? k.tall[1] : 0) * (f.is === "valley" ? -1 : 1)
    if (wide <= 0 || f.is !== "valley" && tall < 0) { refuse(at, `its sizes have to be above 0`, { example }); continue }
    // The sea begins so many meters from the middle of the land on its side.
    const from = f.from ?? half * 0.4, points: readonly Point[] = f.is === "sea" ? [[side === 1 ? from : side === 3 ? -from : 0, side === 2 ? from : side === 0 ? -from : 0]] : line(f, k)
    const outside = points.find(p => Math.max(Math.abs(p[0]), Math.abs(p[1])) > half + (k.line ? 60 : 0))
    if (outside) { refuse(at, `[${outside.join(", ")}] is outside of the land, which goes to ${half} m on each side of its middle`, { example }); continue }
    lines[name] = curve(points)
    shapes.push({
      // The circle around a level square, whose sides are `wide`.
      name, is: k.made, line: points.flatMap(p => [...p]), wide: isLevel(f) ? wide * Math.SQRT2 : wide, high: tall, soft: f.soft ?? k.soft, height: f.height ?? null, of: f.of ?? k.of, side: Math.max(side ?? 0, 0) * 90,
    })
  }
  for (const name in land.plants) {
    const p = land.plants[name]!, at = `land.plants.${name}`, every = p.every ?? EVERY[p.grow]
    if (every === undefined || !Object.hasOwn(EVERY, p.grow)) { refused.push(unknown("plant", p.grow, Object.keys(EVERY), { at })); continue }
    if (!(every >= (TREES.includes(p.grow) ? 1.5 : 0.15))) { refuse(at, `${p.grow} can't stand every ${every} m: ${TREES.includes(p.grow) ? 1.5 : 0.15} m is the least`, { example: `${name}: { grow: "${p.grow}", every: ${EVERY[p.grow]} }` }); continue }
    const on = p.in === undefined ? [] : typeof p.in === "string" ? [p.in] : p.in, all = Object.keys(lines)
    const wrong = [...on, ...Object.keys(p.away_from ?? {})].find(n => !all.includes(n))
    if (wrong !== undefined) { if (!features[wrong]) refused.push(unknown("feature", wrong, all, { at })); continue }
    if ((p.from === undefined) !== (p.to === undefined)) { refuse(at, "from and to are two corners, so both are needed", { example: `${name}: { grow: "${p.grow}", from: [-20, -20], to: [20, 0] }` }); continue }
    const [least, most] = p.size ?? [0.8, 1.2]
    plants.push({ name, kind: p.grow, on: [...on], from_to: p.from && p.to ? [...p.from, ...p.to] : [], every, least, most, away: Object.entries(p.away_from ?? {}).map(([of, meters]) => ({ of, meters })), groups: p.groups ?? 0, dense: p.dense ?? false, color: p.color ?? null })
  }

  const heights: number[] = []
  if (land.height) {
    const n = Math.min(Math.ceil(size / 1.5), 320)
    for (let k = 0; k <= n; k++) for (let i = 0; i <= n; i++) {
      const y = land.height((i / n - 0.5) * size, (k / n - 0.5) * size)
      if (!Number.isFinite(y)) { refuse("land", `height tells ${y} at [${((i / n - 0.5) * size).toFixed(1)}, ${((k / n - 0.5) * size).toFixed(1)}], which is no height`, { example: "height: (x, z) => 4 * Math.sin(x / 20) * Math.cos(z / 25)" }); k = n; break }
      heights.push(Math.round(y * 1000) / 1000)
    }
  }
  const made: LandMade = { size, ground: (GROUNDS as readonly string[]).includes(ground) ? ground : "grass", rough: land.rough ?? 0, seed: land.seed ?? 1, beyond: (BEYOND as readonly string[]).includes(beyond) ? beyond : "hills", snow: land.snow ?? null, shapes, heights, plants }
  ask.begin(made)

  const height = (x: number, z: number): number => ask.at(x, z).y
  const whole: Uneven = { height, holds: () => true, water: null }
  // Without any shape the ground is level, and rooms can stand all over it.
  const level = !shapes.some(s => s.is !== "cover" && s.is !== "fence" && s.is !== "wall") && !made.rough && !land.height, q = half / 2
  const areas: Record<string, SceneArea> = { ground: { from: [-half, -half], to: [half, half], floor: 0, empty: level, ...(level ? {} : { uneven: whole }), spots: { north: [0, -q], east: [q, 0], south: [0, q], west: [-q, 0] } } }
  for (const [n, s] of shapes.entries()) {
    const f = features[s.name]!, p = lines[s.name]!, r = s.wide / 2, wet = isWet(f.is), spots: Record<string, Point> = {}
    if (isLevel(f)) {
      const [x, z] = p[0]!, w = r / Math.SQRT2
      areas[s.name] = { from: [x - w, z - w], to: [x + w, z + w], floor: height(x, z), empty: true }
      continue
    }
    const reach = wet && f.is !== "sea" ? r * 1.35 : r
    let [x0, x1, z0, z1] = f.is === "sea" ? [-half, half, -half, half] : [Math.min(...p.map(a => a[0])) - reach, Math.max(...p.map(a => a[0])) + reach, Math.min(...p.map(a => a[1])) - reach, Math.max(...p.map(a => a[1])) + reach]
    ;[x0, x1, z0, z1] = [Math.max(x0, -half), Math.min(x1, half), Math.max(z0, -half), Math.min(z1, half)]
    const middle = p[Math.floor((p.length - 1) / 2)]!, water = wet ? ask.at(...middle).water ?? s.height ?? null : null
    if (p.length > 1) { spots["start"] = p[0]!; spots["end"] = p[p.length - 1]! }
    // On dry ground at the shore, or else at the ends of the feature.
    for (const [side, dx, dz] of [["north", 0, -1], ["east", 1, 0], ["south", 0, 1], ["west", -1, 0]] as const) {
      let at: Point = p.length > 1 ? p.reduce((a, b) => b[0] * dx + b[1] * dz > a[0] * dx + a[1] * dz ? b : a) : [middle[0] + dx * r * 0.8, middle[1] + dz * r * 0.8]
      if (f.is === "lake" || f.is === "river") for (let d = 0; d < reach + 4; d += 0.25) { at = [middle[0] + dx * d, middle[1] + dz * d]; if (ask.at(...at).shore > 0.9) break }
      if (f.is === "sea") { const i = Math.round(s.side / 90), along = [i === 1 ? 1 : i === 3 ? -1 : 0, i === 2 ? 1 : i === 0 ? -1 : 0] as const; for (let d = -half; d < half; d += 0.25) { at = [along[0] ? along[0] * d : dx * q, along[1] ? along[1] * d : dz * q]; if (ask.at(...at).shore < 0.9) break } }
      spots[side] = [Math.min(Math.max(at[0], -half + 1), half - 1), Math.min(Math.max(at[1], -half + 1), half - 1)]
    }
    spots["middle"] = [Math.min(Math.max(middle[0], x0 + 0.1), x1 - 0.1), Math.min(Math.max(middle[1], z0 + 0.1), z1 - 0.1)]
    if (f.is === "sea") spots["middle"] = spots["south"]!
    const holds = wet
      ? (x: number, z: number, y?: number): boolean => { const g = ask.at(x, z); return g.water !== null && g.whose === n && g.shore < 0 && (y === undefined || y < g.water + 0.05) && (f.is === "sea" || away(p, x, z) <= reach) }
      : (x: number, z: number): boolean => away(p, x, z) <= r
    areas[s.name] = { from: [x0, z0], to: [x1, z1], floor: height(...middle), empty: false, uneven: { height, holds, water, ...(f.is === "sea" ? {} : { along: { is: f.is, line: p, half: r } }) }, spots, ...(wet && water !== null ? { water: { height: water } } : {}) }
  }
  return { made, areas, refused }
}

/** A land that is level everywhere, for places that are laid out without the engine. */
export const levelLand: AskLand = { begin: () => undefined, at: () => ({ y: 0, water: null, shore: 1e6, whose: null }) }
