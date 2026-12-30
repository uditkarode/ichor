/**
 * What stands in the scene of a base by itself: lamp posts, trees, the tables of a café. Each has a name out of its area and what it is,
 * such as "square.lamp_post_2", and a place can take it away with `without`. "bar.tables" are all tables of the bar.
 */
import type { AreaAt, Scene, TreeShape } from "./areas.js"
import type { Block } from "./host.js"
import type { GoneMade } from "./handover.js"
import { inward, meet, RADIANS } from "./flat.js"
import type { Slab } from "./flat.js"
import { nearest, unknown } from "./refusal.js"
import type { Refusal } from "./refusal.js"

/** An object of the file: its name there, x and z of its middle, its width and depth, its bottom and top, and its turn in degrees. */
export type SceneObject = readonly [object: string, x: number, z: number, wide: number, deep: number, low: number, high: number, turn: number]
/** What it is, its object, and those that go with it, such as what lies on a table. */
export type SceneThing = readonly [kind: string, ...SceneObject, ...with_it: SceneObject[]]

export interface StandsAt {
  readonly name: string
  /** "square.lamp_posts" for "square.lamp_post_2". */
  readonly group: string
  readonly kind: string
  readonly area: string
  /** What it takes of the ground. */
  readonly foot: Slab
  readonly low: number
  readonly high: number
  readonly objects: readonly SceneObject[]
  /** Of a tree: its crown, above people. */
  readonly crown?: { readonly from: number; readonly radius: number }
}

/** What stands in none of the areas has this name in the place of theirs. */
export const ELSEWHERE = "elsewhere"

const isShape = (s: TreeShape | Readonly<Record<string, TreeShape>>): s is TreeShape => "trunk" in s && typeof s.trunk === "number"
const blockOf = ([, x, z, wide, deep, low, high, turn]: SceneObject): Block => ({ at: [x, (low + high) / 2, z], half: [wide / 2, (high - low) / 2, deep / 2], turn: turn * RADIANS })
const several = (kind: string): string => /(ch|x|s)$/.test(kind) ? `${kind}es` : `${kind}s`

/** The things of a scene with their names. Numbers go from the north to the south, and one that is alone has none. */
export function standing(scene: Scene, areas: Readonly<Record<string, AreaAt>>): StandsAt[] {
  const shapes = scene.treeShape, shapeOf = (object: string): TreeShape => {
    const s = shapes === undefined ? undefined : isShape(shapes) ? shapes : shapes[object]
    if (!s) throw new Error(`the scene ${scene.file} has the tree ${object} and needs its treeShape`)
    return s
  }
  const holds = (a: AreaAt, x: number, z: number): boolean => { const [u, v] = inward(a.axes, x, z); return Math.abs(u) <= a.hu && Math.abs(v) <= a.hv }
  // Of areas that overlap, the smaller one has what stands in both.
  const homes = Object.values(areas).filter(a => scene.areas[a.name] && scene.areas[a.name]!.part_of === undefined).sort((a, b) => a.hu * a.hv - b.hu * b.hv)
  const found = (scene.things ?? []).map(t => ({ kind: t[0], area: homes.find(a => holds(a, t[2], t[3]))?.name ?? ELSEWHERE, thing: t }))
  const counts = new Map<string, number>()
  for (const f of found) counts.set(`${f.area}.${f.kind}`, (counts.get(`${f.area}.${f.kind}`) ?? 0) + 1)
  const numbers = new Map<string, number>()
  return found.map(({ kind, area, thing }) => {
    const [, object, x, z, wide, deep, low, high, turn, ...more] = thing, key = `${area}.${kind}`, n = (numbers.get(key) ?? 0) + 1, tree = kind === "tree" ? shapeOf(object) : null
    numbers.set(key, n)
    return {
      name: counts.get(key) === 1 ? key : `${key}_${n}`, group: `${area}.${several(kind)}`, kind, area, low, high, objects: [[object, x, z, wide, deep, low, high, turn], ...more],
      foot: { x, z, hu: tree ? tree.trunk : wide / 2, hv: tree ? tree.trunk : deep / 2, turn: turn * RADIANS },
      ...(tree ? { crown: tree.crown } : {}),
    }
  })
}

/** All names that `without` can have. */
export const removable = (all: readonly StandsAt[]): string[] => [...new Set(all.flatMap(s => [s.group, s.name]))]

/** Those that a place takes away by their names or groups. A wrong name goes to `refused`. */
export function taken(all: readonly StandsAt[], without: readonly string[], refused: Refusal[]): Set<StandsAt> {
  const out = new Set<StandsAt>(), names = removable(all)
  for (const w of without) {
    const is = all.filter(s => s.name === w || s.group === w)
    if (is.length) for (const s of is) out.add(s)
    else refused.push(unknown("thing of the scene", w, names, { at: "without", example: names.length ? `without: ["${nearest(w, names)[0]}"]` : "" }))
  }
  return out
}

/** What a room stands on is taken away with it. */
export const under = (all: readonly StandsAt[], room: Slab, low: number, high: number): StandsAt[] => all.filter(s => s.low < high && s.high > low + 0.05 && meet(room, s.foot, 0.03))

/** What of the scenery is in a block, by its name. A tree counts as its trunk up to where its crown begins. */
export const inBlock = (all: readonly StandsAt[], b: Block): StandsAt | null => {
  const low = b.at[1] - b.half[1], high = b.at[1] + b.half[1], s: Slab = { x: b.at[0], z: b.at[2], hu: b.half[0], hv: b.half[2], turn: b.turn }
  return all.find(t => t.low < high && t.high > low && meet(s, t.foot)) ?? all.find(t => t.crown && high > t.crown.from && t.high > low && Math.hypot(t.foot.x - s.x, t.foot.z - s.z) < t.crown.radius) ?? null
}

/** What the engine takes out of the scene for them. */
export const madeGone = (all: Iterable<StandsAt>): GoneMade[] => [...all].flatMap(s => s.objects.map((o): GoneMade => ({ of: o[0], block: blockOf(o) })))
