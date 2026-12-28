/**
 * What a place is built of: the areas of its scene, new rooms and zones, with their walls, doorways, spots and surfaces.
 * `base` asks the engine nothing. fill.ts puts the things into what it returns.
 */
import type { MaterialName } from "ichor"
import type { Base } from "./handover.js"
import type { Block, V3 } from "./host.js"
import { Refusal, unknown } from "./refusal.js"
import { landNames, layLand, levelLand } from "./land.js"
import type { AskLand, LandFacts, Uneven } from "./land.js"
import { axes, block, freeSpans, HEADING, inward, meet, meters, nearestFirst, OPPOSITE, outward, RADIANS, SIDES, slab, within, wrap } from "./flat.js"
import type { Axes, Rect, Side, Slab, Span } from "./flat.js"

// --- What a game writes, with any names

export type Facing = string | number
export interface WhereFacts {
  readonly in?: string
  readonly on?: string
  readonly against?: string
  readonly corner?: string
  readonly next_to?: string
  readonly at?: string | readonly [x: number, y: number, z: number]
  readonly fills?: string
  readonly side?: string
  readonly gap?: number
  readonly height?: number
  readonly shift?: number
  readonly facing?: Facing
}
export interface PutFacts { readonly put: string; readonly where: WhereFacts & { readonly patrol?: readonly string[] } }
export interface RoomFacts {
  readonly room: string
  readonly north_of?: string
  readonly east_of?: string
  readonly south_of?: string
  readonly west_of?: string
  readonly door_to?: string | readonly string[]
  readonly shift?: number
  readonly height?: number
  readonly walls?: string
  readonly floor?: string
  readonly ceiling?: string
  readonly trim?: string
  readonly light?: number
  readonly windows?: readonly string[]
}
export interface ZoneFacts {
  readonly zone: true
  readonly from: readonly [x: number, z: number]
  readonly to: readonly [x: number, z: number]
  readonly spots?: Readonly<Record<string, readonly [x: number, z: number]>>
  /** It is full of water up to `deep`, inside of walls that are a little higher. */
  readonly water?: { readonly deep: number; readonly walls: string | null }
}
export type AreaFacts = RoomFacts | ZoneFacts
/** The part of PlaceDef that says where things are. */
export interface PlaceFacts {
  readonly base?: string
  readonly land?: LandFacts
  readonly look?: string | object
  readonly areas?: Readonly<Record<string, AreaFacts>>
  readonly things: Readonly<Record<string, PutFacts>>
  readonly start: string | { readonly at: string | V3; readonly facing?: Facing }
}

// --- What a scene offers. The files in bases/ are written in it.

export interface Scene {
  /** A glTF file, or nothing for an open floor below the sky. */
  readonly file: string | null
  /** What `ichor help` tells about it. */
  readonly about: string
  readonly start: { readonly at: string; readonly facing: Facing }
  /** Axes that numbers can be along: where they begin, and their degrees clockwise from north. */
  readonly frames?: Readonly<Record<string, { readonly at: readonly [x: number, z: number]; readonly turn: number }>>
  readonly areas: Readonly<Record<string, SceneArea>>
  readonly doorways?: Readonly<Record<string, SceneDoorway>>
  readonly surfaces?: Readonly<Record<string, SceneSurface>>
  /** What new rooms can't cut through, by what people call it. */
  readonly solid?: Readonly<Record<string, SceneBlock>>
}
/** A rectangle between two corners, x to the east and z to the south. */
export interface SceneBlock { readonly frame?: string; readonly from: readonly [x: number, z: number]; readonly to: readonly [x: number, z: number] }
export interface SceneArea extends SceneBlock {
  readonly floor: number
  /** Meters from the floor to the ceiling. Without it there is the sky. */
  readonly height?: number
  readonly walls?: Readonly<Partial<Record<Side, SceneWall>>>
  /** Spots beside middle, north, east, south and west, or in place of them. */
  readonly spots?: Readonly<Record<string, readonly [x: number, z: number]>>
  /** Areas that lie in the same rectangle and don't belong to it. */
  readonly without?: readonly string[]
  /** An empty floor that new rooms can stand on. */
  readonly empty?: boolean
  /** For a part of a land, whose ground goes up and down. */
  readonly uneven?: Uneven
  /** The surface of the water in it. */
  readonly water?: { readonly height: number }
}
export interface SceneWall {
  readonly thick: number
  /** How far things stand from it, for rails and panels. */
  readonly gap?: number
  /** Where a doorway can be cut: parts of the wall along x or z of the frame. */
  readonly doors?: readonly Span[]
}
export interface SceneDoorway {
  /** The area that it closes, and the one that it leads to. */
  readonly of: string
  readonly to: string
  readonly frame?: string
  readonly at: readonly [x: number, z: number]
  /** Degrees clockwise from north of the frame, on the way out. */
  readonly facing: number
  readonly wide: number
  readonly high: number
  /** How far the wall goes into `of` and out of it, seen from `at`. */
  readonly deep: Span
  /** For one that is not in the scene: the material of its frame. It is cut when a place names an area behind it. */
  readonly cut?: { readonly material: string; readonly behind: readonly string[] }
}
export interface SceneSurface {
  readonly area: string
  readonly frame?: string
  /** Its height in the world. */
  readonly height: number
  /** The middles of its rectangles, and their size along x and z of the frame. */
  readonly tops: readonly (readonly [x: number, z: number])[]
  readonly size: readonly [x: number, z: number]
  /** Degrees clockwise from north of the frame, towards those who use it. */
  readonly facing: number
}

export const OPEN: Scene = {
  file: null,
  about: "Level grass of 60 x 60 m below the sky, with hills in the distance. Rooms can stand on it.",
  start: { at: "ground.south", facing: 0 },
  areas: { ground: { from: [-30, -30], to: [30, 30], floor: 0, empty: true, spots: { north: [0, -8], east: [8, 0], south: [0, 8], west: [-8, 0] } } },
}

// --- What comes out

export interface WallAt { readonly thick: number; readonly gap: number; readonly doors: readonly Span[] | null }
export interface AreaAt {
  readonly name: string
  readonly kind: "scene" | "room" | "zone"
  /** Axes around its middle. */
  readonly axes: Axes
  readonly hu: number
  readonly hv: number
  readonly floor: number
  /** Nothing below the open sky. */
  readonly height: number | null
  readonly walls: Readonly<Record<Side, WallAt | null>>
  readonly without: readonly string[]
  /** Whether nothing of a scene is in it, so that nothing has to be asked about it. */
  readonly empty: boolean
  /** Whether new rooms can stand in it. */
  readonly ground: boolean
  /** For a part of a land, whose ground goes up and down. `floor` is then the height at its middle. */
  readonly uneven?: Uneven | undefined
  /** The surface of the water in it. */
  readonly water?: { readonly height: number } | undefined
}
/** The height of the floor of an area at a point. */
export const floorAt = (a: AreaAt, x: number, z: number): number => a.uneven ? a.uneven.height(x, z) : a.floor
export interface DoorAt {
  /** The spots that mean it: "office.door". */
  readonly spots: readonly string[]
  readonly of: string
  readonly to: string
  /** The middle of its threshold. */
  readonly at: V3
  /** The heading of the way out of `of`. */
  readonly heading: number
  readonly wide: number
  readonly high: number
  /** How thick the wall is. */
  readonly deep: number
}
export interface SurfaceAt { readonly name: string; readonly area: string; readonly height: number; readonly tops: readonly Slab[]; readonly heading: number }
export interface WindowAt { readonly area: string; readonly side: Side; readonly at: number; readonly wide: number; readonly low: number; readonly high: number }
export interface Layout {
  readonly base: Base
  readonly areas: Readonly<Record<string, AreaAt>>
  readonly doors: readonly DoorAt[]
  readonly windows: readonly WindowAt[]
  readonly surfaces: Readonly<Record<string, SurfaceAt>>
  /** The places of all spots, "office" and "office.middle" alike. */
  readonly spots: Readonly<Record<string, V3>>
  /** Where the player begins: the spot, if it was told by one, its area, and where they look. */
  readonly start: { readonly spot: string | null; readonly at: V3; readonly area: string | null; readonly facing: Facing | null }
  /** All that is wrong with the areas and the start. `at` of each is where in the place: "areas.office". */
  readonly refused: readonly Refusal[]
}

export const WALL = 0.12
const SLAB = 0.1
const FRAME = 0.06
export const DOOR = { wide: 0.9, high: 2.1 } as const
const WINDOW = { wide: 1.2, low: 0.9, high: 1.2 } as const
const HEIGHT = 2.8
const LUX = 150
/** Skirting boards, and how far the sill of a window comes into the room. */
const SKIRTING = { high: 0.09, thick: 0.015 } as const
const SILL = { deep: 0.04, thick: 0.03 } as const
const WHITE = "paint #ece9e1"
/** A material of a wall. One that is told by a color is painted. */
const painted = (material: string): string => material.startsWith("#") ? `paint ${material}` : material
/** Half of what a doorway takes of a wall. */
const HOLE = DOOR.wide / 2 + FRAME
const MATERIALS = ["oak", "walnut", "pine", "steel", "brass", "iron", "paper", "leather", "plaster", "brick", "concrete", "tiles", "glass", "rubber", "cloth", "plastic", "paint"] as const satisfies readonly MaterialName[]
const HANGS = { north_of: "north", east_of: "east", south_of: "south", west_of: "west" } as const satisfies Record<string, Side>
const EVERYWHERE = ["middle", "north", "east", "south", "west"] as const

const isRoom = (a: AreaFacts): a is RoomFacts => "room" in a
const isAlong = (s: Side): boolean => s === "north" || s === "south"
const list = (x: string | readonly string[] | undefined): readonly string[] => x === undefined ? [] : typeof x === "string" ? [x] : x
const quoted = (names: readonly string[]): string => names.length === 1 ? JSON.stringify(names[0]) : `[${names.map(n => JSON.stringify(n)).join(", ")}]`

export const slabOf = (a: AreaAt): Slab => ({ x: a.axes.x, z: a.axes.z, hu: a.hu, hv: a.hv, turn: a.axes.turn })
/** An area with its walls. */
export const outer = (a: AreaAt): Slab => slab(a.axes, {
  u0: -a.hu - (a.walls.west?.thick ?? 0), u1: a.hu + (a.walls.east?.thick ?? 0),
  v0: -a.hv - (a.walls.north?.thick ?? 0), v1: a.hv + (a.walls.south?.thick ?? 0),
})
const covers = (a: AreaAt, x: number, z: number, slack = 0): boolean => {
  const [u, v] = inward(a.axes, x, z)
  return Math.abs(u) <= a.hu + slack && Math.abs(v) <= a.hv + slack
}

/** Whether a point is in an area: neither in another room that stands in it nor in a part that has a name of its own. */
export function isIn(level: Pick<Layout, "areas" | "doors">, at: V3, area: string): boolean {
  const a = level.areas[area], door = throughDoor(level, at)
  if (a && a.kind !== "zone" && door !== null) return door === area
  if (!a || !covers(a, at[0], at[2])) return false
  if (a.uneven ? !a.uneven.holds(at[0], at[2], at[1]) : at[1] < a.floor - 0.5 || at[1] > a.floor + (a.height ?? 100)) return false
  if (a.without.some(n => level.areas[n] && covers(level.areas[n], at[0], at[2]))) return false
  if (a.kind === "room") return true
  for (const n in level.areas) {
    const r = level.areas[n]!
    if (r.kind === "room" && r !== a && covers(r, at[0], at[2], WALL) && !covers(r, a.axes.x, a.axes.z, WALL)) return false
  }
  return true
}

/** For a point in a doorway, the area on that side of it. */
function throughDoor(level: Pick<Layout, "doors">, at: V3): string | null {
  for (const d of level.doors) {
    const [u, v] = inward(axes(d.at[0], d.at[2], d.heading), at[0], at[2])
    if (Math.abs(u) <= d.wide / 2 + 0.05 && Math.abs(v) <= d.deep / 2 + 0.01 && at[1] >= d.at[1] - 0.3 && at[1] <= d.at[1] + d.high) return v < 0 ? d.to : d.of
  }
  return null
}

/** The smallest area that a point is in. */
export function areaOf(level: Pick<Layout, "areas" | "doors">, at: V3): string | null {
  const door = throughDoor(level, at)
  if (door !== null) return door
  let best: string | null = null, size = Infinity
  for (const n in level.areas) {
    const a = level.areas[n]!
    if (a.hu * a.hv < size && isIn(level, at, n)) [best, size] = [n, a.hu * a.hv]
  }
  return best
}

// --- Names

export interface Names { readonly areas: Readonly<Record<string, readonly string[]>>; readonly surfaces: readonly string[] }

/** The areas of a place with their spots, and its surfaces, for out/names.d.ts. It works for places with mistakes too. */
export function names(place: Pick<PlaceFacts, "base" | "areas" | "land">, scenes: Readonly<Record<string, Scene>>): Names {
  const scene = place.base === undefined ? OPEN : scenes[place.base] ?? OPEN
  const areas: Record<string, readonly string[]> = {}
  if (place.land) { const n = landNames(place.land); for (const a in n) areas[a] = [...EVERYWHERE, ...n[a]!] }
  else for (const n in scene.areas) areas[n] = [...new Set([...EVERYWHERE, ...Object.keys(scene.areas[n]!.spots ?? {}), ...doorwaysOf(scene, n)])]
  for (const n in place.areas) {
    const a = place.areas[n]!
    areas[n] = [...EVERYWHERE, ...(isRoom(a) ? doorNames(list(a.door_to)) : Object.keys(a.spots ?? {}))]
  }
  return { areas, surfaces: Object.keys(scene.surfaces ?? {}) }
}
export const baseNames = (scenes: Readonly<Record<string, Scene>>): readonly string[] => Object.keys(scenes)

const doorwaysOf = (scene: Scene, area: string): string[] => Object.keys(scene.doorways ?? {}).filter(d => scene.doorways![d]!.of === area || scene.doorways![d]!.to === area)
/** One doorway is "door". Where there are more, each is named after where it leads too. */
const doorNames = (to: readonly string[]): string[] => to.length < 2 ? to.map(() => "door") : ["door", ...to.map(t => `door_to_${t}`)]

/** The areas that a place names anywhere in its data. */
function named(place: PlaceFacts, surfaces: Readonly<Record<string, SceneSurface>>): Set<string> {
  const out = new Set<string>()
  const add = (name: unknown): void => {
    if (typeof name !== "string") return
    out.add(name)
    out.add(name.split(".")[0]!)
    if (surfaces[name]) out.add(surfaces[name].area)
  }
  add(typeof place.start === "string" ? place.start : place.start.at)
  for (const a of Object.values(place.areas ?? {})) if (isRoom(a)) for (const x of [a.north_of, a.east_of, a.south_of, a.west_of, ...list(a.door_to)]) add(x)
  for (const { where: t } of Object.values(place.things)) for (const x of [t.in, t.on, t.next_to, t.at, t.fills, t.facing, ...(t.patrol ?? [])]) add(x)
  return out
}

// --- Rooms

interface Plan { name: string; how: RoomFacts; wide: number; deep: number; high: number; hangs: [side: Side, on: string][]; doors: readonly string[] }
/** A part of a side of a room behind which another area is. */
interface Contact { side: Side; from: number; to: number; thick: number; gap: number; doors: Span[] | null; open: boolean }

/** Lays out the areas of a place. `own` are the names of the game's own materials. */
export function base(place: PlaceFacts, scenes: Readonly<Record<string, Scene>>, own: readonly string[] = [], ask: AskLand = levelLand): Layout {
  const refused: Refusal[] = [], materials = [...own, ...MATERIALS]
  const refuse = (at: string, why: string, more: { valid?: readonly string[]; example?: string } = {}): void => { refused.push(new Refusal(why, { at, ...more })) }

  let scene = OPEN
  if (place.base !== undefined) {
    if (scenes[place.base]) scene = scenes[place.base]!
    else refused.push(unknown("base", place.base, Object.keys(scenes), { at: "base" }))
    if (place.land) refuse("land", `a place on the scene ${place.base} has its ground already, so it can't have a land too`)
  }
  const land = place.land && place.base === undefined ? layLand(place.land, ask) : null
  if (land) {
    refused.push(...land.refused)
    scene = { file: null, about: "", start: { at: "ground.middle", facing: 0 }, areas: land.areas }
  }

  const frame = (name: string | undefined): Axes => {
    const f = name === undefined ? undefined : scene.frames?.[name]
    return f ? axes(f.at[0], f.at[1], f.turn * RADIANS) : axes(0, 0, 0)
  }
  const middleOf = (b: SceneBlock): [Axes, number, number, number, number] => {
    const u0 = Math.min(b.from[0], b.to[0]), u1 = Math.max(b.from[0], b.to[0]), v0 = Math.min(b.from[1], b.to[1]), v1 = Math.max(b.from[1], b.to[1])
    const f = frame(b.frame), u = (u0 + u1) / 2, v = (v0 + v1) / 2, [x, z] = outward(f, u, v)
    return [axes(x, z, f.turn), (u1 - u0) / 2, (v1 - v0) / 2, u, v]
  }

  // The areas of the scene.
  const areas: Record<string, AreaAt> = {}
  const spots: Record<string, V3> = {}
  const spotIn = (a: AreaAt, name: string, u: number, v: number): void => {
    const [x, z] = outward(a.axes, u, v)
    const y = floorAt(a, x, z)
    spots[`${a.name}.${name}`] = [x, y, z]
    if (name === "middle") spots[a.name] = [x, y, z]
  }
  const usual = (a: AreaAt): void => {
    const u = a.hu - Math.min(0.6, a.hu / 2), v = a.hv - Math.min(0.6, a.hv / 2)
    spotIn(a, "middle", 0, 0); spotIn(a, "north", 0, -v); spotIn(a, "east", u, 0); spotIn(a, "south", 0, v); spotIn(a, "west", -u, 0)
  }
  for (const name in scene.areas) {
    const s = scene.areas[name]!, [ax, hu, hv, u, v] = middleOf(s)
    const wall = (side: Side): WallAt | null => {
      const w = s.walls?.[side]
      return w ? { thick: w.thick, gap: w.gap ?? 0.01, doors: (w.doors ?? []).map(([p, q]): Span => isAlong(side) ? [p - u, q - u] : [p - v, q - v]) } : null
    }
    const a: AreaAt = {
      name, kind: "scene", axes: ax, hu, hv, floor: s.floor, height: s.height ?? null, without: s.without ?? [], empty: s.empty ?? false, ground: s.empty ?? false, uneven: s.uneven, water: s.water,
      walls: { north: wall("north"), east: wall("east"), south: wall("south"), west: wall("west") },
    }
    areas[name] = a
    usual(a)
    for (const n in s.spots) spotIn(a, n, s.spots[n]![0] - u, s.spots[n]![1] - v)
  }
  const solid = Object.entries(scene.solid ?? {}).map(([name, b]) => { const [a, hu, hv] = middleOf(b); return { name, at: { x: a.x, z: a.z, hu, hv, turn: a.turn } } })

  // What the place adds, read and checked by itself.
  const plans: Record<string, Plan> = {}
  const zones: [string, ZoneFacts][] = []
  for (const name in place.areas) {
    const a = place.areas[name]!, at = `areas.${name}`
    if (scene.areas[name]) { refuse(at, `the scene has an area called ${name} already`, { example: `my_${name}: ...` }); continue }
    if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(name)) { refuse(at, `"${name}" can't be the name of an area: letters, digits and _ can be in it`); continue }
    if (!isRoom(a)) {
      if (Math.min(Math.abs(a.from[0] - a.to[0]), Math.abs(a.from[1] - a.to[1])) < 0.3) refuse(at, `zone ${name} is only ${meters(Math.abs(a.from[0] - a.to[0]))} x ${meters(Math.abs(a.from[1] - a.to[1]))}`, { example: `${name}: zone([0, 0], [4, 3])` })
      else if (a.water && !(a.water.deep >= 0.1 && a.water.deep <= 10)) refuse(at, `the water of ${name} can't be ${meters(a.water.deep)} deep: from 0.1 to 10 m is possible`)
      else if (a.water && scene.file !== null) refuse(at, "pools stand on the open ground and in rooms on it, not in a scene from a file", { example: `base: "open"` })
      else if (a.water?.walls && !/^#[0-9a-fA-F]{6}$/.test(a.water.walls) && !materials.includes(a.water.walls)) refused.push(unknown("material", a.water.walls, materials, { at, example: `walls: "tiles"` }))
      else zones.push([name, a])
      continue
    }
    const size = /^(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?) m$/.exec(a.room), wide = Number(size?.[1]), deep = Number(size?.[2]), high = a.height ?? HEIGHT
    if (!size || Math.min(wide, deep) < 1.2 || Math.max(wide, deep) > 60) { refuse(at, `"${a.room}" is no size for a room: it needs its width and depth, from 1.2 to 60 m`, { example: `${name}: room("4x3 m", { ... })` }); continue }
    if (high < DOOR.high + 0.2 || high > 20) { refuse(at, `${name} can't be ${meters(high)} high: from 2.3 to 20 m is possible`); continue }
    for (const part of ["walls", "floor", "ceiling", "trim"] as const) {
      const m = a[part]
      if (m !== undefined && !/^#[0-9a-fA-F]{6}$/.test(m) && !materials.includes(m)) refused.push(unknown("material", m, materials, { at, example: `${part}: "${part === "floor" ? "oak" : "paint"}"  or  ${part}: "#c8b89a"` }))
    }
    const hangs = (Object.keys(HANGS) as (keyof typeof HANGS)[]).flatMap((k): [Side, string][] => a[k] === undefined ? [] : [[HANGS[k], a[k]]])
    plans[name] = { name, how: a, wide, deep, high, hangs, doors: [...new Set(list(a.door_to))] }
  }
  const all = [...Object.keys(areas), ...Object.keys(place.areas ?? {})]
  for (const p of Object.values(plans)) for (const n of new Set([...p.hangs.map(h => h[1]), ...p.doors])) {
    if (n === p.name) refuse(`areas.${p.name}`, `${n} can't hang on itself or have a door to itself`)
    else if (!all.includes(n)) refused.push(unknown("area", n, all.filter(x => x !== p.name), { at: `areas.${p.name}` }))
  }

  /** The room with its middle at a place, before it is part of the level. */
  const roomAt = (p: Plan, x: number, z: number, turn: number, floor: number): AreaAt => {
    const wall: WallAt = { thick: WALL, gap: 0.01, doors: null }
    return { name: p.name, kind: "room", axes: axes(x, z, turn), hu: p.wide / 2, hv: p.deep / 2, floor, height: p.high, walls: { north: wall, east: wall, south: wall, west: wall }, without: [], empty: true, ground: false }
  }
  /** What a room would cut through. */
  const inWay = (r: AreaAt): string | null => {
    const mine = outer(r)
    for (const n in areas) if (n !== r.name && !areas[n]!.ground && !areas[n]!.uneven && areas[n]!.kind !== "zone" && meet(mine, outer(areas[n]!), 0.01)) return n
    return solid.find(s => meet(mine, s.at, 0.01))?.name ?? null
  }

  /** Where another area is behind the sides of a room. */
  const contacts = (r: AreaAt, t: AreaAt): Contact[] => {
    const under = t.kind === "zone" ? underZone(t) : null
    if (under && under.name !== r.name && !(under.ground || under.height === null)) {
      const z = within(r.axes, slabOf(t))
      return contacts(r, under).flatMap(c => {
        const from = Math.max(c.from, isAlong(c.side) ? z.u0 : z.v0), to = Math.min(c.to, isAlong(c.side) ? z.u1 : z.v1)
        return to > from ? [{ ...c, from, to }] : []
      })
    }
    const o = within(r.axes, slabOf(t)), straight = Math.abs(wrap(r.axes.turn - t.axes.turn)) < 0.002
    return SIDES.flatMap((side): Contact[] => {
      const along = isAlong(side), ahead = side === "south" || side === "east"
      const half = along ? r.hu : r.hv, face = (along ? r.hv : r.hu) + WALL
      const [t0, t1, a0, a1] = along ? [o.v0, o.v1, o.u0, o.u1] : [o.u0, o.u1, o.v0, o.v1]
      const from = Math.max(-half, a0), to = Math.min(half, a1)
      if (to - from < 0.05) return []
      const wall = t.walls[OPPOSITE[side]]
      if (wall) {
        if (!straight || Math.abs((ahead ? t0 : -t1) - wall.thick - face) > 0.02) return []
        const middle = (a0 + a1) / 2
        return [{ side, from, to, thick: wall.thick, gap: wall.gap, doors: wall.doors && wall.doors.map(([p, q]): Span => [p + middle, q + middle]), open: false }]
      }
      // Open ground: there has to be room for a step in front of the side.
      const near = ahead ? t0 : -t1, far = ahead ? t1 : -t0
      return near <= face + 0.1 && far >= face + 0.7 ? [{ side, from, to, thick: 0, gap: 0, doors: null, open: true }] : []
    })
  }
  const underZone = (z: AreaAt): AreaAt | null => {
    let best: AreaAt | null = null
    for (const n in areas) {
      const a = areas[n]!
      if (a.kind !== "zone" && covers(a, z.axes.x, z.axes.z) && (!best || a.hu * a.hv < best.hu * best.hv)) best = a
    }
    return best
  }

  const doors: DoorAt[] = []
  /** Where on the sides of a room a doorway to another area can be: the side and meters along it, or why there is none. */
  const doorway = (r: AreaAt, t: AreaAt): { contact: Contact; at: number } | string => {
    const touching = contacts(r, t)
    if (!touching.length) return "apart"
    let why = "narrow"
    for (const c of touching) {
      const taken: Span[] = doors.flatMap((d): Span[] => {
        const [u, v] = inward(r.axes, d.at[0], d.at[2]), [a, across] = isAlong(c.side) ? [u, v] : [v, u]
        const face = (isAlong(c.side) ? r.hv : r.hu) * (c.side === "south" || c.side === "east" ? 1 : -1)
        return Math.abs(across - face) < 0.4 ? [[a - 2 * HOLE - 0.1, a + 2 * HOLE + 0.1]] : []
      })
      let spans = freeSpans(c.from + HOLE + 0.02, c.to - HOLE - 0.02, taken)
      if (c.doors) {
        const can = c.doors
        spans = spans.flatMap(([p, q]) => can.flatMap(([d, e]): Span[] => { const from = Math.max(p, d + HOLE - 0.02), to = Math.min(q, e - HOLE + 0.02); return to >= from ? [[from, to]] : [] }))
        if (!spans.length) why = "wall"
      }
      const wish = c.open ? 0 : (c.from + c.to) / 2
      const at = nearestFirst(spans, wish, 0.1).find(a => {
        if (!c.open) return true
        const ahead = (isAlong(c.side) ? r.hv : r.hu) + WALL + 0.5, sign = c.side === "south" || c.side === "east" ? 1 : -1
        const [x, z] = isAlong(c.side) ? outward(r.axes, a, sign * ahead) : outward(r.axes, sign * ahead, a)
        return !Object.values(areas).some(o => o.kind === "room" && o.name !== r.name && covers(o, x, z, WALL + 0.3)) && !solid.some(s => meet(s.at, { x, z, hu: 0.3, hv: 0.3, turn: 0 }))
      })
      if (at !== undefined) return { contact: c, at }
    }
    return why
  }

  /** A room beside the areas that it hangs on, or why it can't be there. */
  const beside = (p: Plan, hangs: Plan["hangs"], shift: number | undefined): AreaAt | string => {
    const [side, on] = hangs[0]!, a = areas[on]!, along = isAlong(side), sign = side === "south" || side === "east" ? 1 : -1
    const across = sign * ((along ? a.hv + p.deep / 2 : a.hu + p.wide / 2) + (a.walls[side]?.thick ?? 0) + WALL)
    const half = along ? p.wide / 2 : p.deep / 2, long = along ? a.hu : a.hv
    const toIt = p.doors.includes(on)
    const reach = long + half - (toIt ? 2 * HOLE + 0.04 : Math.min(1, half, long))
    let wishes: number[]
    const second = hangs[1]
    if (second) {
      const [s2, on2] = second, b = areas[on2]!
      if (isAlong(s2) === along) return `it can't be ${side} of ${on} and ${s2} of ${on2} at once`
      const o = within(a.axes, outer(b)), after = s2 === "south" || s2 === "east"
      wishes = [along ? (after ? o.u1 + half + WALL : o.u0 - half - WALL) : (after ? o.v1 + half + WALL : o.v0 - half - WALL)]
      if (Math.abs(wishes[0]!) > reach) return `${side} of ${on} and ${s2} of ${on2}, it touches ${on} no more`
    } else if (shift !== undefined) {
      if (Math.abs(shift) > reach) return `with a shift of ${meters(shift)} it leaves the ${side} wall of ${on}, which goes to ${meters(long)} from its middle`
      wishes = [shift]
    } else wishes = nearestFirst([[-reach, reach]], 0, 0.1)
    let why = ""
    for (const w of wishes) {
      const [x, z] = along ? outward(a.axes, w, across) : outward(a.axes, across, w)
      const r = roomAt(p, x, z, a.axes.turn, a.floor), blocker = inWay(r)
      if (blocker) { why ||= `it would cut into ${blocker}`; continue }
      if (toIt && typeof doorway(r, a) === "string") { why ||= `no doorway fits between it and ${on}: ${doorHint(a, side)}`; continue }
      return r
    }
    return why
  }
  const doorHint = (a: AreaAt, side: Side): string => {
    const can = a.walls[side]?.doors
    if (!can) return `it needs ${meters(2 * HOLE)} of wall that both share`
    return can.length ? `the ${side} wall of ${a.name} has room for one only at a shift of ${can.map(([p, q]) => q - p < 2 * HOLE + 0.1 ? meters((p + q) / 2) : `${meters(p + HOLE)} to ${meters(q - HOLE)}`).join(" or ")}` : `the ${side} wall of ${a.name} can't have doorways`
  }
  /** A room on open ground, as near to its middle as there is room. */
  const onGround = (p: Plan, a: AreaAt): AreaAt | string => {
    const nu = a.hu - p.wide / 2 - WALL - 1, nv = a.hv - p.deep / 2 - WALL - 1
    let best: AreaAt | null = null, far = Infinity
    for (let u = 0; u <= nu; u += 0.5) for (let v = 0; v <= nv; v += 0.5) if (u * u + v * v < far) for (const [su, sv] of [[1, 1], [-1, 1], [1, -1], [-1, -1]] as const) {
      const [x, z] = outward(a.axes, su * u, sv * v), r = roomAt(p, x, z, a.axes.turn, a.floor), mine = outer(r)
      if (inWay(r) || Object.values(areas).some(o => o.kind === "room" && meet({ ...mine, hu: mine.hu + 1, hv: mine.hv + 1 }, outer(o)))) continue
      best = r
      far = u * u + v * v
      break
    }
    return best ?? `there is no room for it on ${a.name}`
  }

  const write = (p: Plan, hangs: Plan["hangs"], doorTo = p.doors, size = p.how.room): string => {
    const parts = hangs.map(([s, on]) => `${s}_of: "${on}"`)
    if (doorTo.length) parts.push(`door_to: ${quoted(doorTo)}`)
    return `${p.name}: room("${size}", { ${parts.join(", ")} })`
  }

  // Zones first, for they need nothing, and then each room after those that it hangs on.
  for (const [name, z] of zones) {
    const x = (z.from[0] + z.to[0]) / 2, y = (z.from[1] + z.to[1]) / 2
    const a = { name, kind: "zone", axes: axes(x, y, 0), hu: Math.abs(z.from[0] - z.to[0]) / 2, hv: Math.abs(z.from[1] - z.to[1]) / 2, floor: 0, height: null, walls: { north: null, east: null, south: null, west: null }, without: [], empty: false, ground: false } as const
    areas[name] = a
    const u = underZone(a)
    areas[name] = { ...a, floor: u?.floor ?? 0, height: u?.height ?? null, empty: u?.empty ?? false, uneven: u?.uneven && { ...u.uneven, holds: () => true } }
  }
  const waiting = new Set(Object.values(plans).filter(p => p.hangs.every(h => h[1] !== p.name && all.includes(h[1]))).map(p => p.name))
  const failed = new Set(Object.keys(place.areas ?? {}).filter(n => !areas[n] && !waiting.has(n)))
  for (let moved = true; moved;) {
    moved = false
    for (const name of [...waiting]) {
      const p = plans[name]!
      if (p.hangs.some(h => failed.has(h[1]))) { waiting.delete(name); failed.add(name); moved = true; continue }
      if (!p.hangs.every(h => areas[h[1]])) continue
      waiting.delete(name)
      moved = true
      const grounds = Object.values(areas).filter(a => a.ground), doorOn = p.doors.filter(d => areas[d])
      let r: AreaAt | string
      if (p.hangs.length) r = beside(p, p.hangs, p.how.shift)
      else {
        // Without a word about where it is, it goes to a side of an area that its doorway leads to, or onto open ground.
        const on = grounds.find(g => p.doors.includes(g.name)) ?? grounds[0]
        r = on ? onGround(p, on) : land ? "the land has no level ground for it. Give it a feature such as yard: { is: \"level\", at: [0, 0], wide: 14 }" : "it does not say where it is: north_of, east_of, south_of or west_of an area"
        for (const d of doorOn) if (!areas[d]!.ground && areas[d]!.kind !== "zone") for (const s of SIDES) if (typeof r === "string" || !p.doors.some(x => x === d && typeof doorway(r as AreaAt, areas[d]!) !== "string")) { const b = beside(p, [[s, d]], p.how.shift); if (typeof b !== "string") r = b }
      }
      if (typeof r !== "string") { areas[name] = r; usual(r); continue }
      failed.add(name)
      // Other sides, and without a shift, that would work.
      const on = p.hangs[0]?.[1] ?? doorOn[0] ?? Object.keys(scene.areas)[0]!, valid: string[] = []
      let example = ""
      if (p.how.shift !== undefined && p.hangs.length && typeof beside(p, p.hangs, undefined) !== "string") { valid.push("no shift"); example = write(p, p.hangs) }
      if (areas[on]!.kind !== "zone" && !areas[on]!.ground) for (const s of SIDES) if (typeof beside(p, [[s, on]], undefined) !== "string") { valid.push(`${s}_of: "${on}"`); example ||= write(p, [[s, on]]) }
      refuse(`areas.${name}`, `there is no room for ${name}${p.hangs.length ? ` ${p.hangs[0]![0]} of ${p.hangs[0]![1]}` : ""}: ${r}`, { valid, example: example || write(p, [["north", on]], p.doors.length ? p.doors : [on], "3x2.5 m") })
    }
  }
  for (const name of waiting) {
    const ring = [name]
    for (let at = name; ;) { at = plans[at]!.hangs.map(h => h[1]).find(n => waiting.has(n))!; if (ring.includes(at)) { ring.splice(0, ring.indexOf(at)); break } ring.push(at) }
    if (ring[0] === name && ring.every(n => n >= name)) refuse(`areas.${name}`, `${ring.map((n, i) => `${n} hangs on ${ring[(i + 1) % ring.length]}`).join(" and ")}, so none of them has a place`, { example: write(plans[name]!, [["north", Object.keys(scene.areas)[0]!]]) })
  }

  // Spots of zones, and a part that lies in another area takes its floor.
  for (const [name, z] of zones) {
    const a = areas[name]!, u = underZone(a)
    if (u) areas[name] = { ...a, floor: u.uneven ? u.uneven.height(a.axes.x, a.axes.z) : u.floor, height: u.height, empty: u.empty, uneven: u.uneven && { ...u.uneven, holds: () => true } }
    usual(areas[name]!)
    for (const n in z.spots) {
      const [x, y] = z.spots[n]!
      if (!covers(a, x, y, 0.01)) refuse(`areas.${name}`, `spot ${n} at ${x}, ${y} is not in ${name}, which goes from ${z.from.join(", ")} to ${z.to.join(", ")}`)
      else spotIn(areas[name]!, n, x - a.axes.x, y - a.axes.z)
    }
  }

  // Doorways. A hole is what they take out of the walls of rooms.
  const holes: { area: string; side: Side; at: number; half: number; low: number; high: number }[] = []
  const boxes: Base["boxes"] = [], cuts: Block[] = []
  const box = (a: Axes, r: Rect, y0: number, y1: number, material: string, thin = false): void => { if (r.u1 - r.u0 > 0.001 && r.v1 - r.v0 > 0.001 && y1 - y0 > 0.001) boxes.push({ block: block(a, r, y0, y1), material, ...(thin ? { thin } : {}) }) }
  for (const [name, z] of zones) {
    const a = areas[name]
    if (!a || !z.water) continue
    const { deep, walls } = z.water, t = 0.4, { hu: u, hv: v } = a, high = a.floor + deep + 0.15
    box(a.axes, { u0: -u, u1: u, v0: -v, v1: v }, a.floor, a.floor + deep, "water")
    if (walls === null) continue
    for (const s of [-1, 1]) {
      box(a.axes, { u0: s < 0 ? -u - t : u, u1: s < 0 ? -u : u + t, v0: -v - t, v1: v + t }, a.floor, high, painted(walls))
      box(a.axes, { u0: -u, u1: u, v0: s < 0 ? -v - t : v, v1: s < 0 ? -v : v + t }, a.floor, high, painted(walls))
    }
  }
  /** The boards and frames of a room, or nothing when it has none of its own: white in a painted room. */
  const trimOf = (how: RoomFacts): string | null => how.trim ? painted(how.trim) : /^(paint|plaster|#.*)$/.test(how.walls ?? "paint") ? WHITE : null
  /** A frame around an opening whose axes look out of it, from `v0` to `v1`. */
  const jambs = (a: Axes, wide: number, high: number, floor: number, v0: number, v1: number, material: string): void => {
    const h = wide / 2
    box(a, { u0: -h - FRAME, u1: -h, v0, v1 }, floor, floor + high + FRAME, material)
    box(a, { u0: h, u1: h + FRAME, v0, v1 }, floor, floor + high + FRAME, material)
    box(a, { u0: -h, u1: h, v0, v1 }, floor + high, floor + high + FRAME, material)
  }
  for (const p of Object.values(plans)) {
    const r = areas[p.name]
    if (!r) continue
    p.doors.forEach((to, i) => {
      const t = areas[to]
      if (!t || to === p.name) return
      const spot = [...(i === 0 ? [`${p.name}.door`] : []), ...(p.doors.length > 1 ? [`${p.name}.door_to_${to}`] : [])]
      const same = doors.findIndex(d => d.of === to && d.to === p.name)
      if (same >= 0) { doors[same] = { ...doors[same]!, spots: [...doors[same]!.spots, ...spot] }; return }
      const d = doorway(r, t)
      if (typeof d === "string") {
        const touching = Object.values(areas).filter(o => o !== r && typeof doorway(r, o) !== "string").map(o => o.name)
        const why = d === "apart" ? `${p.name} does not touch ${to}` : d === "wall" ? `no doorway fits between ${p.name} and ${to}: ${doorHint(t, OPPOSITE[contacts(r, t)[0]!.side])}` : `${p.name} and ${to} share too little free wall for a doorway: it needs ${meters(2 * HOLE)}`
        refuse(`areas.${p.name}`, `${why}${d === "apart" ? `: ${touching.length ? `it touches ${touching.join(" and ")}` : "it touches no area"}` : ""}`, { valid: touching.map(n => `door_to: "${n}"`), example: touching.length ? write(p, p.hangs, [touching[0]!]) : write(p, [["north", to]], [to]) })
        return
      }
      const { contact: c, at: along } = d, sign = c.side === "south" || c.side === "east" ? 1 : -1
      const face = sign * (isAlong(c.side) ? r.hv : r.hu), deep = WALL + c.thick, mid = face + sign * deep / 2
      const [x, z] = isAlong(c.side) ? outward(r.axes, along, mid) : outward(r.axes, mid, along)
      const door: DoorAt = { spots: spot, of: p.name, to, at: [x, r.floor, z], heading: wrap(r.axes.turn + HEADING[c.side]), wide: DOOR.wide, high: DOOR.high, deep }
      doors.push(door)
      holes.push({ area: p.name, side: c.side, at: along, half: HOLE, low: 0, high: DOOR.high + FRAME })
      const other = t.kind === "zone" ? underZone(t)! : t
      if (other.kind === "room" && other !== r && !c.open) {
        const [u, v] = inward(other.axes, x, z)
        holes.push({ area: other.name, side: OPPOSITE[c.side], at: isAlong(c.side) ? u : v, half: HOLE, low: 0, high: DOOR.high + FRAME })
      }
      // The axes of the doorway look out of the room, which is their -v.
      const a = axes(x, z, door.heading), out = deep / 2 + Math.max(c.gap, 0.01), in_ = deep / 2 + 0.01
      jambs(a, DOOR.wide, DOOR.high, r.floor, -out, in_, trimOf(p.how) ?? "oak")
      if (other.kind === "scene" && !c.open) {
        cuts.push(block(a, { u0: -HOLE, u1: HOLE, v0: -deep / 2 - c.gap - 0.1, v1: deep / 2 - WALL + 0.06 }, r.floor + 0.005, r.floor + DOOR.high + FRAME))
        box(a, { u0: -HOLE, u1: HOLE, v0: -deep / 2, v1: c.thick - deep / 2 }, r.floor - SLAB, r.floor, p.how.floor ?? "oak")
      }
    })
  }
  // Doorways of the scene itself, and those that it can have.
  const wanted = named(place, scene.surfaces ?? {})
  for (const [name] of zones) { const u = underZone(areas[name]!); if (u) wanted.add(u.name) }
  for (const name in scene.doorways) {
    const s = scene.doorways[name]!, f = frame(s.frame), [x, z] = outward(f, s.at[0], s.at[1]), of = areas[s.of]!, floor = of.floor
    if (s.cut && ![`${s.of}.${name}`, `${s.to}.${name}`, ...s.cut.behind].some(n => wanted.has(n))) continue
    const heading = wrap(f.turn + s.facing * RADIANS), a = axes(x, z, heading)
    doors.push({ spots: [`${s.of}.${name}`, `${s.to}.${name}`], of: s.of, to: s.to, at: [x, floor, z], heading, wide: s.wide, high: s.high, deep: s.deep[0] + s.deep[1] })
    if (!s.cut) continue
    cuts.push(block(a, { u0: -s.wide / 2 - FRAME, u1: s.wide / 2 + FRAME, v0: -s.deep[1], v1: s.deep[0] }, floor + 0.005, floor + s.high + FRAME))
    jambs(a, s.wide, s.high, floor, -s.deep[1], s.deep[0], s.cut.material)
  }
  for (const d of doors) for (const s of d.spots) spots[s] = d.at

  // Windows, spread over the parts of a side that nothing else is behind.
  const windows: WindowAt[] = []
  for (const p of Object.values(plans)) {
    const r = areas[p.name]
    if (!r) continue
    const seen = new Set(p.how.windows ?? [])
    for (const w of seen) if (!(SIDES as readonly string[]).includes(w)) refused.push(unknown("side", w, SIDES, { at: `areas.${p.name}` }))
    const spansOf = (side: Side): Span[] => {
      const half = isAlong(side) ? r.hu : r.hv
      const behind = Object.values(areas).flatMap((o): Span[] => o === r || o.kind === "zone" || o.ground || o.height === null && o.kind === "scene" ? [] : contacts(r, o).filter(c => c.side === side).map((c): Span => [c.from - 0.2, c.to + 0.2]))
      const mine = holes.filter(h => h.area === r.name && h.side === side).map((h): Span => [h.at - h.half - 0.15, h.at + h.half + 0.15])
      return freeSpans(-half + 0.2, half - 0.2, [...behind, ...mine]).filter(([a, b]) => b - a >= 0.8)
    }
    for (const side of SIDES) if (seen.has(side)) {
      const spans = spansOf(side)
      if (!spans.length) {
        const valid = SIDES.filter(s => spansOf(s).length)
        refuse(`areas.${p.name}`, `${p.name} can't have a window to the ${side}: what is behind that wall is not outside, or a doorway takes it`, { valid, example: `windows: ${quoted(valid.length ? [valid[0]!] : [])}` })
      }
      for (const [a, b] of spans) {
        const n = Math.max(1, Math.floor((b - a) / 2.2)), wide = Math.min(WINDOW.wide, b - a - 0.1), high = Math.min(WINDOW.high, p.high - WINDOW.low - 0.3)
        for (let i = 0; i < n; i++) {
          const at = a + (b - a) * (i + 0.5) / n
          windows.push({ area: r.name, side, at, wide, low: WINDOW.low, high })
          holes.push({ area: r.name, side, at, half: wide / 2, low: WINDOW.low, high: WINDOW.low + high })
        }
      }
    }
  }

  // The rooms themselves: floor, ceiling, walls around the holes, windows and lamps.
  const lamps: Base["lamps"] = []
  for (const p of Object.values(plans)) {
    const r = areas[p.name]
    if (!r) continue
    const f = r.floor, top = f + p.high, whole: Rect = { u0: -r.hu - WALL, u1: r.hu + WALL, v0: -r.hv - WALL, v1: r.hv + WALL }
    cuts.push(block(r.axes, { u0: whole.u0 + 0.005, u1: whole.u1 - 0.005, v0: whole.v0 + 0.005, v1: whole.v1 - 0.005 }, f - SLAB, top + SLAB))
    box(r.axes, whole, f - SLAB, f, p.how.floor ?? "oak")
    box(r.axes, whole, top, top + SLAB, painted(p.how.ceiling ?? WHITE))
    const walls = painted(p.how.walls ?? "paint"), trim = trimOf(p.how), frames = trim ?? "oak"
    for (const side of SIDES) {
      const along = isAlong(side), sign = side === "south" || side === "east" ? 1 : -1, half = along ? r.hu + WALL : r.hv, face = along ? r.hv : r.hu
      const [n0, n1] = sign > 0 ? [face, face + WALL] : [-face - WALL, -face]
      const part = (a0: number, a1: number, y0: number, y1: number, material = walls, thin = 0): void =>
        box(r.axes, along ? { u0: a0, u1: a1, v0: n0 + thin, v1: n1 - thin } : { u0: n0 + thin, u1: n1 - thin, v0: a0, v1: a1 }, f + y0, f + y1, material)
      /** Something on the inner side of the wall, that sticks out by `out`. */
      const inside = (a0: number, a1: number, y0: number, y1: number, out: number, material: string): void => {
        const [i0, i1] = sign > 0 ? [face - out, face] : [-face, -face + out]
        box(r.axes, along ? { u0: a0, u1: a1, v0: i0, v1: i1 } : { u0: i0, u1: i1, v0: a0, v1: a1 }, f + y0, f + y1, material, true)
      }
      if (trim) {
        const ends = holes.filter(h => h.area === r.name && h.side === side && !h.low).map((h): Span => [h.at - h.half, h.at + h.half])
        for (const [a0, a1] of freeSpans(-(along ? r.hu : r.hv), along ? r.hu : r.hv, ends)) inside(a0, a1, 0, SKIRTING.high, SKIRTING.thick, trim)
      }
      let at = -half
      for (const h of holes.filter(h => h.area === r.name && h.side === side).sort((a, b) => a.at - b.at)) {
        part(at, h.at - h.half, 0, p.high)
        part(h.at - h.half, h.at + h.half, 0, h.low)
        part(h.at - h.half, h.at + h.half, h.high, p.high)
        at = h.at + h.half
        if (!h.low) continue
        const b = 0.04
        inside(h.at - h.half - SILL.deep, h.at + h.half + SILL.deep, h.low - SILL.thick, h.low, SILL.deep, frames)
        for (const [a0, a1] of [[-h.half, -h.half + b], [-b / 2, b / 2], [h.half - b, h.half]] as const) part(h.at + a0, h.at + a1, h.low, h.high, frames, 0.03)
        for (const [q0, q1] of [[-h.half + b, -b / 2], [b / 2, h.half - b]] as const) {
          part(h.at + q0, h.at + q1, h.low, h.low + b, frames, 0.03)
          part(h.at + q0, h.at + q1, h.high - b, h.high, frames, 0.03)
          part(h.at + q0, h.at + q1, h.low + b, h.high - b, "glass", WALL / 2 - 0.004)
        }
      }
      part(at, half, 0, p.high)
    }
    const lux = p.how.light ?? LUX
    if (lux > 0) {
      const nu = Math.ceil(p.wide / 5), nv = Math.ceil(p.deep / 5), n = nu * nv, down = p.high - 0.25
      // What reaches the floor straight from the nearest lamp, and what the walls send back when they mirror 0.6 of the light.
      const all = 2 * (p.wide * p.deep + (p.wide + p.deep) * p.high), lumen = lux / (1 / (4 * Math.PI * down * down * n) + 0.6 / 0.4 / all) / n
      for (let i = 0; i < nu; i++) for (let k = 0; k < nv; k++) {
        const [x, z] = outward(r.axes, ((i + 0.5) / nu - 0.5) * p.wide, ((k + 0.5) / nv - 0.5) * p.deep)
        lamps.push({ at: [x, f + down, z], lumen })
      }
    }
  }

  // Surfaces of the scene.
  const surfaces: Record<string, SurfaceAt> = {}
  for (const name in scene.surfaces) {
    const s = scene.surfaces[name]!, f = frame(s.frame)
    surfaces[name] = { name, area: s.area, height: s.height, heading: wrap(f.turn + s.facing * RADIANS), tops: s.tops.map(([u, v]) => { const [x, z] = outward(f, u, v); return { x, z, hu: s.size[0] / 2, hv: s.size[1] / 2, turn: f.turn } }) }
  }

  /** Nothing grows in rooms, before their doorways and where the player begins. */
  const clearings = (): number[] => [
    ...Object.values(plans).flatMap(p => { const r = areas[p.name]; return r ? [r.axes.x, r.axes.z, r.hu + WALL + 0.12, r.hv + WALL + 0.12, r.axes.turn] : [] }),
    ...doors.flatMap(d => [d.at[0], d.at[2], d.wide / 2 + 0.2, 1.3, d.heading]), start.at[0], start.at[2], 0.5, 0.5, 0,
  ]

  // Where the player begins.
  const told = typeof place.start === "string" ? { at: place.start } : place.start
  const begin = (at: string, facing: Facing | null): Layout["start"] => ({ spot: at, at: spots[at]!, area: at.split(".")[0]!, facing })
  const facing = ("facing" in told ? told.facing : undefined) ?? null
  let start = begin(scene.start.at, scene.start.facing)
  if (typeof told.at !== "string") start = { spot: null, at: told.at, area: areaOf({ areas, doors }, [told.at[0], told.at[1] + 0.1, told.at[2]]), facing }
  else if (spots[told.at]) start = begin(told.at, facing)
  else if (!failed.has(told.at.split(".")[0]!)) refused.push(unknown("spot", told.at, Object.keys(spots), { at: "start", example: `start: "${scene.start.at}"` }))
  // Someone has to be able to get into each room, unless they begin in it.
  for (const p of Object.values(plans)) if (areas[p.name] && p.name !== start.area && !p.doors.length && !doors.some(d => d.of === p.name || d.to === p.name)) {
    const touching = Object.values(areas).filter(o => o.name !== p.name && typeof doorway(areas[p.name]!, o) !== "string").map(o => o.name)
    refuse(`areas.${p.name}`, `${p.name} has no doorway, so nobody can get in`, { valid: touching.map(n => `door_to: "${n}"`), example: write(p, p.hangs, [touching[0] ?? p.hangs[0]?.[1] ?? "ground"]) })
  }
  const look = place.look
  return {
    base: { ...(land ? { land: land.made } : {}), clear: scene.file === null ? clearings() : [], spots: Object.values(spots).flat(), scene: scene.file, look: typeof look === "string" ? { from: look } : look ?? {}, start: start.at, cuts, boxes, lamps, doorways: doors.map(d => ({ at: [d.at[0], d.at[1] + d.high / 2, d.at[2]], half: [d.wide / 2, d.high / 2, d.deep / 2], turn: d.heading })) },
    areas, doors, windows, surfaces, spots, start, refused,
  }
}
