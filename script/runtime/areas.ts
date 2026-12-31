/**
 * What a place is built of: the areas of its scene, new rooms and zones, with their walls, doorways, spots and surfaces.
 * `base` asks the engine nothing. fill.ts puts the things into what it returns.
 */
import type { MaterialName } from "ichor"
import type { FileMaterials } from "./defs.js"
import { saidOf } from "./handover.js"
import type { Base } from "./handover.js"
import type { Block, V3 } from "./host.js"
import { Refusal, unknown } from "./refusal.js"
import { landNames, layLand, levelLand } from "./land.js"
import type { AskLand, LandFacts, Uneven } from "./land.js"
import { DOOR, doorwaysTold, FRAME, holeOf, panesIn, readOpenings, readRoof, WINDOW } from "./openings.js"
import type { DoorwayFacts, OpeningFacts, Pane } from "./openings.js"
import { madeGone, standing, taken as takenAway, under } from "./scenery.js"
import type { SceneThing, StandsAt } from "./scenery.js"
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
export interface RoomFacts extends OpeningFacts {
  readonly room: string
  /** The middle of a room that stands by itself, and its turn in degrees. */
  readonly at?: readonly [x: number, z: number]
  readonly turn?: number
  readonly north_of?: string
  readonly east_of?: string
  readonly south_of?: string
  readonly west_of?: string
  readonly shift?: number
  readonly height?: number
  readonly walls?: string
  readonly outside?: string
  readonly floor?: string
  readonly boards?: "north_south" | "east_west"
  readonly ceiling?: string
  readonly trim?: string
  readonly light?: number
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
  readonly clothBoxes?: Base["cloth_boxes"]
  readonly land?: LandFacts
  readonly without?: readonly string[]
  readonly look?: string | object
  readonly areas?: Readonly<Record<string, AreaFacts>>
  readonly things: Readonly<Record<string, PutFacts>>
  readonly start: string | { readonly at: string | V3; readonly facing?: Facing }
}

// --- What a scene offers. The files in bases/ are written in it.

export interface Scene {
  /** A glTF file, or nothing for an open floor below the sky. */
  readonly file: string | null
  /** Whether the file is in the folder assets of the game, and not in that of the engine. */
  readonly own?: boolean
  /** What the game says about the materials of the file, and who made it. */
  readonly materials?: FileMaterials
  readonly credit?: string
  /** The nodes in the file that nobody shall see. */
  readonly hidden?: readonly string[]
  /** What one hears outside. */
  readonly outside?: string
  /** What `ichor help` tells about it. */
  readonly about: string
  readonly start: { readonly at: string; readonly facing: Facing }
  /** Axes that numbers can be along: where they begin, and their degrees clockwise from north. */
  readonly frames?: Readonly<Record<string, { readonly at: readonly [x: number, z: number]; readonly turn: number }>>
  readonly areas: Readonly<Record<string, SceneArea>>
  readonly doorways?: Readonly<Record<string, SceneDoorway>>
  readonly surfaces?: Readonly<Record<string, SceneSurface>>
  /** What new rooms can't cut through, by what people call it. */
  /** With `thing` it is one of those that `without` can take away, such as "square.kiosk". It is solid for as long as that stands there. */
  readonly solid?: Readonly<Record<string, SceneBlock & { readonly thing?: string }>>
  /** What stands in it by itself and can be taken away. */
  readonly things?: readonly SceneThing[]
  /**
   * The trunk and the crown of its trees, for what is worked out around them: `trunk` is half of how wide it is, and `crown` begins at a
   * height above the ground and goes as far around the trunk as `radius`. Where they differ, each has its own by the name of its object.
   */
  readonly treeShape?: TreeShape | Readonly<Record<string, TreeShape>>
}
export interface TreeShape { readonly trunk: number; readonly crown: { readonly from: number; readonly radius: number } }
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
  /** The area that it is a part of, as the place behind a counter is of a bar. What stands in it has the name of that one: "bar.stools". */
  readonly part_of?: string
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
/** A point that a place names. On a land its height counts from the ground there, or from the floor of the room there. */
export const pointIn = (areas: Readonly<Record<string, AreaAt>>, at: V3): V3 => {
  const all = Object.values(areas), land = all.find(a => a.uneven?.holds(at[0], at[2]))
  return land ? [at[0], floorAt(all.find(a => a.kind === "room" && covers(a, at[0], at[2])) ?? land, at[0], at[2]) + at[1], at[2]] : at
}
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
  /** What of the scene stands there, and what the place or its rooms took away. */
  readonly standing: readonly StandsAt[]
  readonly gone: readonly StandsAt[]
  /** Where the player begins: the spot, if it was told by one, its area, and where they look. */
  readonly start: { readonly spot: string | null; readonly at: V3; readonly area: string | null; readonly facing: Facing | null }
  /** All that is wrong with the areas and the start. `at` of each is where in the place: "areas.office". */
  readonly refused: readonly Refusal[]
}

export const WALL = 0.12
const SLAB = 0.1
/** How thick the layer is that lies on the outer side of a wall with another material there. */
const SKIN = 0.03
/** Slates. */
const ROOF = "concrete #59606a"
const HEIGHT = 2.8
const LUX = 150
/** Skirting boards, and how far the sill of a window comes into the room. */
const SKIRTING = { high: 0.09, thick: 0.015 } as const
const SILL = { deep: 0.04, thick: 0.03 } as const
const WHITE = "paint #ece9e1"
/** A material of a wall. One that is told by a color is painted. */
const painted = (material: string): string => material.startsWith("#") ? `paint ${material}` : material
const MATERIALS = ["oak", "walnut", "pine", "steel", "brass", "iron", "paper", "leather", "plaster", "brick", "concrete", "tiles", "glass", "rubber", "cloth", "plastic", "paint", "opal"] as const satisfies readonly MaterialName[]
const HANGS = { north_of: "north", east_of: "east", south_of: "south", west_of: "west" } as const satisfies Record<string, Side>
const EVERYWHERE = ["middle", "north", "east", "south", "west"] as const

const isRoom = (a: AreaFacts): a is RoomFacts => "room" in a
const isAlong = (s: Side): boolean => s === "north" || s === "south"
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
    if (r.kind === "room" && r !== a && covers(r, at[0], at[2], WALL) && !(a.kind === "zone" && covers(r, a.axes.x, a.axes.z, WALL))) return false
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
    areas[n] = [...EVERYWHERE, ...(isRoom(a) ? doorNames(doorwaysTold(a).map(d => d.to)) : Object.keys(a.spots ?? {}))]
  }
  return { areas, surfaces: Object.keys(scene.surfaces ?? {}) }
}
/** What stands in a scene, without any place on it. */
export const standingIn = (scene: string, scenes: Readonly<Record<string, Scene>>): readonly StandsAt[] => scenes[scene]?.things ? base({ base: scene, things: {}, start: scenes[scene].start.at }, scenes).standing : []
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
  for (const a of Object.values(place.areas ?? {})) if (isRoom(a)) for (const x of [a.north_of, a.east_of, a.south_of, a.west_of, ...doorwaysTold(a).map(d => d.to)]) add(x)
  for (const { where: t } of Object.values(place.things)) for (const x of [t.in, t.on, t.next_to, t.at, t.fills, t.facing, ...(t.patrol ?? [])]) add(x)
  return out
}

// --- Rooms

interface Plan { name: string; how: RoomFacts; wide: number; deep: number; high: number; hangs: [side: Side, on: string][]; doors: readonly DoorwayFacts[]; panes: readonly Pane[]; roof: ReturnType<typeof readRoof> }
/** A part of a side of a room behind which another area is. */
interface Contact { side: Side; from: number; to: number; thick: number; gap: number; doors: Span[] | null; open: boolean }

/** Lays out the areas of a place. `own` are the names of the game's own materials. */
export function base(place: PlaceFacts, scenes: Readonly<Record<string, Scene>>, own: readonly string[] = [], ask: AskLand = levelLand): Layout {
  const refused: Refusal[] = [], materials = [...own, ...MATERIALS]
  const refuse = (at: string, why: string, more: { valid?: readonly string[]; example?: string } = {}): void => { refused.push(new Refusal(why, { at, ...more })) }

  let scene = OPEN
  if (place.clothBoxes !== undefined) {
    if (!place.base) refuse("clothBoxes", "these boxes stand for the fixed scenery of a base")
    for (const [i, box] of place.clothBoxes.entries()) {
      if (box.at.length !== 3 || !box.at.every(Number.isFinite) || box.size.length !== 3 || !box.size.every(x => Number.isFinite(x) && x > 0))
        refuse(`clothBoxes[${i}]`, "a box needs a center and three positive lengths in meters")
      if (!Number.isFinite(box.turn ?? 0) || !((box.rough ?? 0.5) >= 0 && (box.rough ?? 0.5) <= 1))
        refuse(`clothBoxes[${i}]`, "turn is in degrees and rough is from 0 to 1")
    }
  }
  if (place.base !== undefined) {
    if (scenes[place.base]) scene = scenes[place.base]!
    else refused.push(unknown("base", place.base, Object.keys(scenes), { at: "base" }))
    if (place.land) refuse("land", `a place on the scene ${place.base} has its ground already, so it can't have a land too`)
  }
  const land = place.land && place.base === undefined ? layLand(place.land, ask, materials) : null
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
  const stands = standing(scene, areas), gone = takenAway(stands, place.without ?? [], refused)
  if (place.without?.length && !scene.things) refuse("without", "it takes away what stands in the scene of a base, such as lamp posts and tables, and this place has none", { example: `base: "honore", without: ["square.lamp_posts"]` })
  const solid = Object.entries(scene.solid ?? {}).map(([name, b]) => { const [a, hu, hv] = middleOf(b); return { name, thing: b.thing ?? null, at: { x: a.x, z: a.z, hu, hv, turn: a.turn } } }).filter(s => ![...gone].some(t => t.name === s.thing)).map(s => ({ ...s, at: stands.find(t => t.name === s.thing)?.foot ?? s.at }))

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
    for (const part of ["walls", "outside", "floor", "ceiling", "trim"] as const) {
      const m = a[part]
      if (m !== undefined && !/^#[0-9a-fA-F]{6}$/.test(m) && !materials.includes(m)) refused.push(unknown("material", m, materials, { at, example: `${part}: "${part === "floor" ? "oak" : "paint"}"  or  ${part}: "#c8b89a"` }))
    }
    const hangs = (Object.keys(HANGS) as (keyof typeof HANGS)[]).flatMap((k): [Side, string][] => a[k] === undefined ? [] : [[HANGS[k], a[k]]])
    if (a.at && hangs.length) { refuse(at, `at already says where ${name} is, so ${hangs[0]![0]}_of can't be told too`, { example: `${name}: room("${a.room}", { at: [${a.at.join(", ")}] })` }); continue }
    if (a.turn !== undefined && !a.at) { refuse(at, `only a room with at can have a turn. One beside another room or area is turned as that is`, { example: `${name}: room("${a.room}", { at: [0, 0], turn: ${a.turn} })` }); continue }
    plans[name] = { name, how: a, wide, deep, high, hangs, ...readOpenings(name, a, wide / 2, deep / 2, high, refused), roof: readRoof(name, a, materials, refused) }
  }
  const all = [...Object.keys(areas), ...Object.keys(place.areas ?? {})]
  for (const p of Object.values(plans)) for (const n of new Set([...p.hangs.map(h => h[1]), ...p.doors.map(d => d.to)])) {
    if (n === p.name) refuse(`areas.${p.name}`, `${n} can't hang on itself or have a door to itself`)
    else if (!all.includes(n)) refused.push(unknown("area", n, all.filter(x => x !== p.name), { at: `areas.${p.name}` }))
  }

  /** The room with its middle at a place, before it is part of the level. */
  const roomAt = (p: Plan, x: number, z: number, turn: number, floor: number): AreaAt => {
    const wall: WallAt = { thick: WALL, gap: 0.01, doors: null }
    return { name: p.name, kind: "room", axes: axes(x, z, turn), hu: p.wide / 2, hv: p.deep / 2, floor, height: p.high, walls: { north: wall, east: wall, south: wall, west: wall }, without: [], empty: true, ground: false }
  }
  /** Rooms under the open sky of a scene, such as on its street, with the lowest ground below them. Beside one there is place for others. */
  const outdoors = new Map<string, number>()
  /** A street, a square or the like. */
  const isOpen = (a: AreaAt): boolean => a.kind === "scene" && a.height === null
  /** What a room would cut through. */
  const inWay = (r: AreaAt, outdoor = false): string | null => {
    const mine = outer(r)
    for (const n in areas) if (n !== r.name && !areas[n]!.ground && !areas[n]!.uneven && areas[n]!.kind !== "zone" && !(outdoor && isOpen(areas[n]!)) && meet(mine, outer(areas[n]!), 0.01)) return n
    const s = solid.find(s => meet(mine, s.at, 0.01)), on = s?.thing
    return s ? on ? `${s.name}, which without: ["${on}"] takes away` : s.name : null
  }
  /** The heights of the ground below a room that stands on a street, on a square or on open ground, or why it can't stand there. */
  const groundBelow = (r: AreaAt): { low: number; high: number; uneven: boolean } | string => {
    const o = outer(r), ax = axes(o.x, o.z, o.turn), open = Object.values(areas).filter(a => isOpen(a)), nearest = (x: number, z: number, more: number): AreaAt | null => open.filter(a => covers(a, x, z, more)).sort((a, b) => a.hu * a.hv - b.hu * b.hv)[0] ?? null
    const point = (x: number, z: number): string => `[${Math.round(x * 10) / 10}, ${Math.round(z * 10) / 10}]`, all = open.slice(0, 8).map(a => a.name).join(", "), home = nearest(o.x, o.z, 0.2)
    if (!home) return `${point(o.x, o.z)} is on none of the ground that is open to the sky: ${all}`
    let low = Infinity, high = -Infinity, uneven = false
    for (const u of [-1, 0, 1]) for (const v of [-1, 0, 1]) {
      const [x, z] = outward(ax, u * o.hu, v * o.hv), a = nearest(x, z, 0) ?? nearest(x, z, 0.6)
      if (!a) return `its corner at ${point(x, z)} would be outside of ${home.name}, which goes from ${point(home.axes.x - home.hu, home.axes.z - home.hv)} to ${point(home.axes.x + home.hu, home.axes.z + home.hv)}`
      const y = floorAt(a, x, z)
      ;[low, high, uneven] = [Math.min(low, y), Math.max(high, y), uneven || !!a.uneven]
    }
    if (uneven && high - low > 0.3) return `the ground goes up by ${meters(high - low)} below it. Give the land a feature there such as yard: { is: "level", at: ${point(o.x, o.z)}, wide: ${Math.ceil(2 * Math.max(o.hu, o.hv) + 3)} }`
    return { low, high: uneven ? high + 0.02 : high, uneven }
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
  const doorway = (r: AreaAt, t: AreaAt, how: Omit<DoorwayFacts, "to"> = {}): { contact: Contact; at: number } | string => {
    const all = contacts(r, t), touching = how.side === undefined ? all : all.filter(c => c.side === how.side), half = holeOf(how), panes = plans[r.name]?.panes ?? []
    if (!all.length) return "apart"
    if (!touching.length) return "side"
    // A room that stands by itself opens to the middle of what it leads to.
    if (outdoors.has(r.name) && all.length > 1) {
      const [u, v] = inward(r.axes, t.axes.x, t.axes.z), far = (c: Contact): number => (c.side === "east" ? u : c.side === "west" ? -u : 0) / r.hu + (c.side === "south" ? v : c.side === "north" ? -v : 0) / r.hv
      touching.sort((a, b) => far(b) - far(a))
    }
    let why = "narrow"
    for (const c of touching) {
      const taken: Span[] = doors.flatMap((d): Span[] => {
        const [u, v] = inward(r.axes, d.at[0], d.at[2]), [a, across] = isAlong(c.side) ? [u, v] : [v, u]
        const face = (isAlong(c.side) ? r.hv : r.hu) * (c.side === "south" || c.side === "east" ? 1 : -1)
        return Math.abs(across - face) < 0.4 ? [[a - holeOf(d) - half - 0.1, a + holeOf(d) + half + 0.1]] : []
      })
      const beside = panes.filter(p => p.side === c.side).map((p): Span => [p.at - p.wide / 2 - half - 0.1, p.at + p.wide / 2 + half + 0.1])
      let spans = freeSpans(c.from + half + 0.02, c.to - half - 0.02, [...taken, ...beside])
      if (!spans.length && freeSpans(c.from + half + 0.02, c.to - half - 0.02, taken).length) why = "window"
      if (c.doors) {
        const can = c.doors
        spans = spans.flatMap(([p, q]) => can.flatMap(([d, e]): Span[] => { const from = Math.max(p, d + half - 0.02), to = Math.min(q, e - half + 0.02); return to >= from ? [[from, to]] : [] }))
        if (!spans.length) why = "wall"
      }
      if (how.shift !== undefined) { const s = how.shift; if (!spans.some(([p, q]) => s >= p - 0.005 && s <= q + 0.005)) { why = "shift"; continue } spans = [[s, s]] }
      const places = nearestFirst(spans, c.open ? 0 : (c.from + c.to) / 2, 0.1)
      const isFree = (a: number, strict: boolean): boolean => {
        if (!c.open) return true
        const ahead = (isAlong(c.side) ? r.hv : r.hu) + WALL + 0.5, sign = c.side === "south" || c.side === "east" ? 1 : -1
        const [x, z] = isAlong(c.side) ? outward(r.axes, a, sign * ahead) : outward(r.axes, sign * ahead, a)
        return !Object.values(areas).some(o => o.kind === "room" && o.name !== r.name && covers(o, x, z, WALL + 0.3)) && !solid.some(s => meet(s.at, { x, z, hu: 0.3, hv: 0.3, turn: 0 }))
          && !(outdoors.has(r.name) && (!covers(t, x, z, 0.1) || strict && stands.some(s => !gone.has(s) && meet(s.foot, { x, z, hu: half, hv: half, turn: r.axes.turn }))))
      }
      const at = places.find(a => isFree(a, true)) ?? places.find(a => isFree(a, false))
      if (at !== undefined) return { contact: c, at }
    }
    return why
  }

  /** A room beside the areas that it hangs on, or why it can't be there. */
  const beside = (p: Plan, hangs: Plan["hangs"], shift: number | undefined): AreaAt | string => {
    const [side, on] = hangs[0]!, a = areas[on]!, outdoor = outdoors.has(on) || isOpen(a), along = isAlong(side), sign = side === "south" || side === "east" ? 1 : -1
    const across = sign * ((along ? a.hv + p.deep / 2 : a.hu + p.wide / 2) + (a.walls[side]?.thick ?? 0) + WALL)
    const half = along ? p.wide / 2 : p.deep / 2, long = along ? a.hu : a.hv
    const toIt = p.doors.find(d => d.to === on)
    const reach = long + half - (toIt ? 2 * holeOf(toIt) + 0.04 : Math.min(1, half, long))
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
      let r = roomAt(p, x, z, a.axes.turn, a.floor)
      const blocker = inWay(r, outdoor), below = outdoor && !blocker ? groundBelow(r) : null
      if (blocker) { why ||= `it would cut into ${blocker}`; continue }
      if (typeof below === "string") { why ||= below; continue }
      // Rooms of one house have one floor, and the first one tells how high that is.
      if (below && isOpen(a)) r = { ...r, floor: below.high }
      if (below && Math.abs(below.high - r.floor) > 0.3) { why ||= `the ground there is ${meters(Math.abs(below.high - r.floor))} ${below.high > r.floor ? "higher" : "lower"} than the floor of ${on}`; continue }
      if (below) outdoors.set(p.name, below.low); else outdoors.delete(p.name)
      if (toIt && typeof doorway(r, a, toIt) === "string") { why ||= `no doorway fits between it and ${on}: ${doorHint(a, side, toIt)}`; continue }
      return r
    }
    return why
  }
  const doorHint = (a: AreaAt, side: Side, how: { readonly wide?: number } = {}): string => {
    const can = a.walls[side]?.doors, half = holeOf(how)
    if (!can) return `it needs ${meters(2 * half)} of wall that both share`
    return can.length ? `the ${side} wall of ${a.name} has room for one only at a shift of ${can.map(([p, q]) => q - p < 2 * half + 0.1 ? meters((p + q) / 2) : `${meters(p + half)} to ${meters(q - half)}`).join(" or ")}` : `the ${side} wall of ${a.name} can't have doorways`
  }
  /** A room by itself at a point. */
  const standAt = (p: Plan, x: number, z: number): AreaAt | string => {
    const r = roomAt(p, x, z, wrap((p.how.turn ?? 0) * RADIANS), 0), blocker = inWay(r, true)
    if (blocker) return `it would cut into ${blocker}`
    const below = groundBelow(r)
    if (typeof below === "string") return below
    outdoors.set(p.name, below.low)
    return { ...r, floor: below.high }
  }
  /** The nearest point beside one where it can't stand, for the refusal. */
  const nearestFor = (p: Plan, [x, z]: readonly [number, number]): readonly [number, number] | null => {
    // First on the ground that its doorway leads to.
    const to = p.doors.map(d => areas[d.to]).filter(a => a?.kind === "scene" && a.height === null)
    for (const there of to.length ? [true, false] : [false]) for (let far = 1; far <= 20; far++) for (let k = 0; k < 16; k++) {
      const q = [Math.round((x + far * Math.sin(k * Math.PI / 8)) * 10) / 10, Math.round((z - far * Math.cos(k * Math.PI / 8)) * 10) / 10] as const
      if ((!there || to.some(a => covers(a!, ...q))) && typeof standAt(p, ...q) !== "string") return q
    }
    return null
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

  const write = (p: Plan, hangs: Plan["hangs"], doorTo: readonly string[] = p.doors.map(d => d.to), size = p.how.room, at = p.how.at): string => {
    const parts = hangs.length || !at ? hangs.map(([s, on]) => `${s}_of: "${on}"`) : [`at: [${at.join(", ")}]`, ...(p.how.turn ? [`turn: ${p.how.turn}`] : [])]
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
      const grounds = Object.values(areas).filter(a => a.ground), doorOn = p.doors.map(d => d.to).filter(d => areas[d])
      let r: AreaAt | string
      if (p.how.at) r = standAt(p, ...p.how.at)
      else if (p.hangs.length) r = beside(p, p.hangs, p.how.shift)
      else {
        // Without a word about where it is, it goes to a side of an area that its doorway leads to, or onto open ground.
        const on = grounds.find(g => doorOn.includes(g.name)) ?? grounds[0]
        r = on ? onGround(p, on) : land ? "the land has no level ground for it. Give it a feature such as yard: { is: \"level\", at: [0, 0], wide: 14 }" : "it does not say where it is: at: [x, z] on the ground, or north_of, east_of, south_of or west_of an area"
        for (const d of doorOn) if (!areas[d]!.ground && areas[d]!.kind !== "zone") for (const s of SIDES) if (typeof r === "string" || !doorOn.some(x => x === d && typeof doorway(r as AreaAt, areas[d]!) !== "string")) { const b = beside(p, [[s, d]], p.how.shift); if (typeof b !== "string") r = b }
      }
      if (typeof r !== "string") { areas[name] = r; usual(r); continue }
      failed.add(name)
      if (p.how.at) {
        const q = nearestFor(p, p.how.at)
        // Where that is on other ground than its doorway leads to, the doorway leads there.
        const on = q ? Object.values(areas).filter(a => a.kind === "scene" && a.height === null && covers(a, ...q)).map(a => a.name) : []
        const doorTo = !on.length || p.doors.some(d => on.includes(d.to)) || p.doors.some(d => areas[d.to]?.kind !== "scene") ? undefined : [on[0]!]
        refuse(`areas.${name}`, `${name} can't stand at [${p.how.at.join(", ")}]: ${r}`, { valid: q ? [`at: [${q.join(", ")}]`] : [], example: write(p, [], doorTo, undefined, q ?? p.how.at) })
        outdoors.delete(name)
        continue
      }
      // Other sides, and without a shift, that would work.
      const on = p.hangs[0]?.[1] ?? doorOn[0] ?? Object.keys(scene.areas)[0]!, valid: string[] = []
      let example = ""
      if (p.how.shift !== undefined && p.hangs.length && typeof beside(p, p.hangs, undefined) !== "string") { valid.push("no shift"); example = write(p, p.hangs) }
      if (areas[on]!.kind !== "zone" && !areas[on]!.ground) for (const s of SIDES) if (typeof beside(p, [[s, on]], undefined) !== "string") { valid.push(`${s}_of: "${on}"`); example ||= write(p, [[s, on]]) }
      refuse(`areas.${name}`, `there is no room for ${name}${p.hangs.length ? ` ${p.hangs[0]![0]} of ${p.hangs[0]![1]}` : ""}: ${r}`, { valid, example: example || write(p, [["north", on]], p.doors.length ? undefined : [on], "3x2.5 m") })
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
  const box = (a: Axes, r: Rect, y0: number, y1: number, material: string, how: { thin?: true; floor?: true; along_z?: boolean; pane?: true } = {}): void => { if (r.u1 - r.u0 > 0.001 && r.v1 - r.v0 > 0.001 && y1 - y0 > 0.001) boxes.push({ block: block(a, r, y0, y1), material, ...how }) }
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
    p.doors.forEach((how, i) => {
      const { to } = how, t = areas[to], wide = how.wide ?? DOOR.wide, high = how.high ?? DOOR.high, half = holeOf(how)
      if (!t || to === p.name) return
      const spot = [...(i === 0 ? [`${p.name}.door`] : []), ...(p.doors.length > 1 ? [`${p.name}.door_to_${to}`] : [])]
      const same = doors.findIndex(d => d.of === to && d.to === p.name)
      if (same >= 0) { doors[same] = { ...doors[same]!, spots: [...doors[same]!.spots, ...spot] }; return }
      const d = doorway(r, t, how)
      if (typeof d === "string") {
        if (d === "window" || d === "shift" || d === "side") {
          const sides = SIDES.filter(s => typeof doorway(r, t, { ...how, side: s }) !== "string"), free = typeof doorway(r, t, { wide, high }) !== "string", what = `a doorway of ${meters(wide)} to ${to} does not fit into ${how.side === undefined ? "a" : `the ${how.side}`} wall of ${p.name}`
          refuse(`areas.${p.name}`, d === "window" ? `${what}: the window beside it leaves too little wall` : d === "side" ? `${to} is not behind the ${how.side} wall of ${p.name}` : `${what} with a shift of ${meters(how.shift!)}`, { valid: sides.map(s => `side: "${s}"`), example: `door_to: { to: "${to}"${sides[0] ? `, side: "${sides[0]}"` : ""}${free && wide !== DOOR.wide ? `, wide: ${wide}` : ""} }` })
          return
        }
        const touching = Object.values(areas).filter(o => o !== r && typeof doorway(r, o) !== "string").map(o => o.name)
        const why = d === "apart" ? `${p.name} does not touch ${to}` : d === "wall" ? `no doorway fits between ${p.name} and ${to}: ${doorHint(t, OPPOSITE[contacts(r, t)[0]!.side], how)}` : `${p.name} and ${to} share too little free wall for a doorway: it needs ${meters(2 * half)}`
        refuse(`areas.${p.name}`, `${why}${d === "apart" ? `: ${touching.length ? `it touches ${touching.join(" and ")}` : "it touches no area"}` : ""}`, { valid: touching.map(n => `door_to: "${n}"`), example: touching.length ? write(p, p.hangs, [touching[0]!]) : write(p, [["north", to]], [to]) })
        return
      }
      const { contact: c, at: along } = d, sign = c.side === "south" || c.side === "east" ? 1 : -1
      const face = sign * (isAlong(c.side) ? r.hv : r.hu), deep = WALL + c.thick, mid = face + sign * deep / 2
      const [x, z] = isAlong(c.side) ? outward(r.axes, along, mid) : outward(r.axes, mid, along)
      const door: DoorAt = { spots: spot, of: p.name, to, at: [x, r.floor, z], heading: wrap(r.axes.turn + HEADING[c.side]), wide, high, deep }
      if (t.kind === "room" && high > (t.height ?? high) - 0.1) { refuse(`areas.${p.name}`, `a doorway of ${meters(high)} is too high for ${to}, whose ceiling is at ${meters(t.height!)}`, { example: `door_to: { to: "${to}", wide: ${wide}, high: ${Math.floor((t.height! - 0.1) * 10) / 10} }` }); return }
      doors.push(door)
      holes.push({ area: p.name, side: c.side, at: along, half, low: 0, high: high + FRAME })
      // Nothing of the scene stands right before the way in from outside.
      if (c.open && outdoors.has(p.name)) { const [ax, az] = isAlong(c.side) ? outward(r.axes, along, mid + sign * (deep / 2 + 0.6)) : outward(r.axes, mid + sign * (deep / 2 + 0.6), along); for (const s of under(stands, { x: ax, z: az, hu: isAlong(c.side) ? half : 0.6, hv: isAlong(c.side) ? 0.6 : half, turn: r.axes.turn }, r.floor, r.floor + high)) gone.add(s) }
      const other = t.kind === "zone" ? underZone(t)! : t
      if (other.kind === "room" && other !== r && !c.open) {
        const [u, v] = inward(other.axes, x, z)
        holes.push({ area: other.name, side: OPPOSITE[c.side], at: isAlong(c.side) ? u : v, half, low: 0, high: high + FRAME })
      }
      // The axes of the doorway look out of the room, which is their -v.
      const a = axes(x, z, door.heading), out = deep / 2 + Math.max(c.gap, 0.01), in_ = deep / 2 + 0.01
      jambs(a, wide, high, r.floor, c.open && p.how.outside !== undefined ? -out - SKIN : -out, in_, trimOf(p.how) ?? "oak")
      if (other.kind === "scene" && !c.open) {
        cuts.push(block(a, { u0: -half, u1: half, v0: -deep / 2 - c.gap - 0.1, v1: deep / 2 - WALL + 0.06 }, r.floor + 0.005, r.floor + high + FRAME))
        box(a, { u0: -half, u1: half, v0: -deep / 2, v1: c.thick - deep / 2 }, r.floor - SLAB, r.floor, p.how.floor ?? "oak")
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

  /** Parts of a side of a room that another room, or a part of a building, is behind. */
  const behind = (r: AreaAt, side: Side): Span[] => Object.values(areas).flatMap((o): Span[] => o === r || o.kind === "zone" || o.ground || o.height === null && o.kind === "scene" ? [] : contacts(r, o).filter(c => c.side === side).map((c): Span => [c.from, c.to]))

  // Windows: first those with a size, and then usual ones, spread over the parts of a side that nothing else is behind.
  const windows: WindowAt[] = []
  for (const p of Object.values(plans)) {
    const r = areas[p.name]
    if (!r) continue
    for (const w of p.panes) {
      const other = Object.values(areas).find(o => o !== r && o.kind !== "zone" && !o.ground && !(o.height === null && o.kind === "scene") && contacts(r, o).some(c => c.side === w.side && c.from < w.at + w.wide / 2 && c.to > w.at - w.wide / 2))
      if (other) { refuse(`areas.${p.name}`, `${p.name} can't have a window there in its ${w.side} wall: ${other.name} is behind it`, { valid: SIDES.filter(s => !behind(r, s).length).map(s => `side: "${s}"`), example: `door_to: { to: "${other.name}", wide: ${w.wide} }  makes a wide opening between both` }); continue }
      windows.push({ area: r.name, side: w.side, at: w.at, wide: w.wide, low: w.low, high: w.high })
      holes.push({ area: r.name, side: w.side, at: w.at, half: w.wide / 2, low: w.low, high: w.low + w.high })
    }
    const seen = new Set((p.how.windows ?? []).filter(w => typeof w === "string"))
    for (const w of seen) if (!(SIDES as readonly string[]).includes(w)) refused.push(unknown("side", w, SIDES, { at: `areas.${p.name}` }))
    const spansOf = (side: Side): Span[] => {
      const half = isAlong(side) ? r.hu : r.hv
      const mine = holes.filter(h => h.area === r.name && h.side === side).map((h): Span => [h.at - h.half - 0.15, h.at + h.half + 0.15])
      return freeSpans(-half + 0.2, half - 0.2, [...behind(r, side).map(([a, b]): Span => [a - 0.2, b + 0.2]), ...mine]).filter(([a, b]) => b - a >= 0.8)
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
  const lamps: Base["lamps"] = [], roofs: Base["roofs"] = []
  for (const p of Object.values(plans)) {
    const r = areas[p.name]
    if (!r) continue
    const f = r.floor, top = f + p.high, whole: Rect = { u0: -r.hu - WALL, u1: r.hu + WALL, v0: -r.hv - WALL, v1: r.hv + WALL }
    cuts.push(block(r.axes, { u0: whole.u0 + 0.005, u1: whole.u1 - 0.005, v0: whole.v0 + 0.005, v1: whole.v1 - 0.005 }, f - SLAB, top + SLAB))
    // What the room stands on goes, and its floor goes down to the lowest ground around it.
    for (const s of under(stands, outer(r), f - SLAB, top)) gone.add(s)
    const bottom = Math.min(f - SLAB, (outdoors.get(p.name) ?? f) - 0.05)
    const boards = { floor: true, along_z: p.how.boards !== "east_west" } as const
    box(r.axes, whole, bottom, f, p.how.floor ?? "oak", boards)
    box(r.axes, whole, top, top + SLAB, painted(p.how.ceiling ?? WHITE), boards)
    const walls = painted(p.how.walls ?? "paint"), trim = trimOf(p.how), frames = trim ?? "oak", outside = p.how.outside === undefined ? null : painted(p.how.outside)
    for (const side of SIDES) {
      const along = isAlong(side), sign = side === "south" || side === "east" ? 1 : -1, half = along ? r.hu + WALL : r.hv, face = along ? r.hv : r.hu
      const [n0, n1] = sign > 0 ? [face, face + WALL] : [-face - WALL, -face]
      const part = (a0: number, a1: number, y0: number, y1: number, material = walls, thin = 0, how: { pane?: true } = {}): void =>
        box(r.axes, along ? { u0: a0, u1: a1, v0: n0 + thin, v1: n1 - thin } : { u0: n0 + thin, u1: n1 - thin, v0: a0, v1: a1 }, f + y0, f + y1, material, { along_z: !along, ...how })
      /** Something on the inner side of the wall, that sticks out by `out`. */
      const inside = (a0: number, a1: number, y0: number, y1: number, out: number, material: string): void => {
        const [i0, i1] = sign > 0 ? [face - out, face] : [-face, -face + out]
        box(r.axes, along ? { u0: a0, u1: a1, v0: i0, v1: i1 } : { u0: i0, u1: i1, v0: a0, v1: a1 }, f + y0, f + y1, material, { thin: true, along_z: !along })
      }
      if (trim) {
        const ends = holes.filter(h => h.area === r.name && h.side === side && !h.low).map((h): Span => [h.at - h.half, h.at + h.half])
        for (const [a0, a1] of freeSpans(-(along ? r.hu : r.hv), along ? r.hu : r.hv, ends)) inside(a0, a1, 0, SKIRTING.high, SKIRTING.thick, trim)
      }
      // The outer layer, where nothing else touches the wall, from the ground to the top of the ceiling.
      const end = (along ? r.hu + SKIN : r.hv) + WALL, out = outside ? freeSpans(-end, end, behind(r, side).map(([b0, b1]): Span => [b0 - WALL, b1 + WALL])) : []
      const skin = (a0: number, a1: number, y0: number, y1: number): void => {
        for (const [p0, p1] of out) {
          const from = Math.max(a0, p0), to = Math.min(a1, p1), [o0, o1] = sign > 0 ? [n1, n1 + SKIN] : [n0 - SKIN, n0]
          if (to > from) box(r.axes, along ? { u0: from, u1: to, v0: o0, v1: o1 } : { u0: o0, u1: o1, v0: from, v1: to }, f + y0, f + y1, outside!, { along_z: !along })
        }
      }
      skin(-end, end, bottom - f, 0)
      skin(-end, end, p.high, p.high + SLAB)
      skin(-end, -half, 0, p.high)
      skin(half, end, 0, p.high)
      const wall = (a0: number, a1: number, y0: number, y1: number): void => { part(a0, a1, y0, y1); if (y1 > y0 && a1 > a0) skin(a0, a1, y0, y1) }
      let at = -half
      for (const h of holes.filter(h => h.area === r.name && h.side === side).sort((a, b) => a.at - b.at)) {
        wall(at, h.at - h.half, 0, p.high)
        wall(h.at - h.half, h.at + h.half, 0, h.low)
        wall(h.at - h.half, h.at + h.half, h.high, p.high)
        at = h.at + h.half
        if (!h.low) continue
        const b = 0.04, long = 2 * h.half, n = Math.max(panesIn(long), long > 0.69 && long <= WINDOW.wide ? 2 : 1)
        if (h.low > 0.3) inside(h.at - h.half - SILL.deep, h.at + h.half + SILL.deep, h.low - SILL.thick, h.low, SILL.deep, frames)
        // The bars between the panes, and each pane in its frame.
        const bars = Array.from({ length: n + 1 }, (_, i): Span => i === 0 ? [-h.half, -h.half + b] : i === n ? [h.half - b, h.half] : [long * i / n - h.half - b / 2, long * i / n - h.half + b / 2])
        for (const [a0, a1] of bars) part(h.at + a0, h.at + a1, h.low, h.high, frames, 0.03)
        for (let i = 0; i < n; i++) {
          const q0 = bars[i]![1], q1 = bars[i + 1]![0]
          part(h.at + q0, h.at + q1, h.low, h.low + b, frames, 0.03)
          part(h.at + q0, h.at + q1, h.high - b, h.high, frames, 0.03)
          part(h.at + q0, h.at + q1, h.low + b, h.high - b, "glass", WALL / 2 - 0.004, { pane: true })
        }
      }
      wall(at, half, 0, p.high)
    }
    if (p.roof) {
      const { is, pitch, eaves } = p.roof, of = p.roof.of ? painted(p.roof.of) : ROOF, y = top + SLAB, grown = (e: number): Rect => ({ u0: whole.u0 - e, u1: whole.u1 + e, v0: whole.v0 - e, v1: whole.v1 + e })
      const skin = outside ? SKIN : 0, over = grown(skin + eaves), body = grown(skin)
      if (is === "flat") box(r.axes, over, y, y + 0.12, of)
      else {
        // The ridge goes along the longer side. The walls go on up to the roof, so that its eaves end above the ceiling.
        const wide = body.u1, deep = body.v1, turned = deep > wide, [long, short] = turned ? [deep, wide] : [wide, deep], slope = Math.tan(pitch * RADIANS), lift = eaves * slope, high = short * slope, gable = outside ?? walls
        for (const e of [{ ...body, v1: body.v0 + WALL }, { ...body, v0: body.v1 - WALL }, { ...body, u1: body.u0 + WALL, v0: body.v0 + WALL, v1: body.v1 - WALL }, { ...body, u0: body.u1 - WALL, v0: body.v0 + WALL, v1: body.v1 - WALL }]) box(r.axes, e, y, y + lift, gable)
        roofs.push({ at: [r.axes.x, y + lift, r.axes.z], half: [long, short], turn: wrap(r.axes.turn + (turned ? Math.PI / 2 : 0)), high, eaves, hip: is === "hip", material: of, gable })
        cuts.push(block(r.axes, over, y, y + lift + high + 0.2))
      }
    }
    const lux = p.how.light ?? LUX
    if (lux > 0) {
      const nu = Math.ceil(p.wide / 5), nv = Math.ceil(p.deep / 5), n = nu * nv, down = p.high - 0.25
      // What reaches the floor straight from the nearest lamp, and what the walls send back when they mirror 0.6 of the light.
      const all = 2 * (p.wide * p.deep + (p.wide + p.deep) * p.high), lumen = lux / (1 / (4 * Math.PI * down * down * n) + 0.6 / 0.4 / all) / n
      for (let i = 0; i < nu; i++) for (let k = 0; k < nv; k++) {
        const [x, z] = outward(r.axes, ((i + 0.5) / nu - 0.5) * p.wide, ((k + 0.5) / nv - 0.5) * p.deep)
        lamps.push({ at: [x, f + down, z], lumen, hangs: p.high - down })
      }
    }
  }

  // Surfaces of the scene, without those that were taken away.
  const surfaces: Record<string, SurfaceAt> = {}
  for (const name in scene.surfaces) {
    const s = scene.surfaces[name]!, f = frame(s.frame)
    const tops = s.tops.map(([u, v]) => { const [x, z] = outward(f, u, v); return { x, z, hu: s.size[0] / 2, hv: s.size[1] / 2, turn: f.turn } }).filter(t => ![...gone].some(g => meet(g.foot, { ...t, hu: 0.05, hv: 0.05 })))
    if (tops.length) surfaces[name] = { name, area: s.area, height: s.height, heading: wrap(f.turn + s.facing * RADIANS), tops }
  }

  // A spot of the ground that a room stands on now goes to the nearest free ground beside it.
  const housed = (x: number, z: number, but: string): boolean => [...outdoors.keys()].some(n => n !== but && areas[n] && covers(areas[n], x, z, WALL + 0.45))
  for (const s in spots) {
    const home = areas[s.split(".")[0]!], [x, , z] = spots[s]!
    if (!home || home.kind === "room" || home.kind === "zone" && housed(home.axes.x, home.axes.z, "") || doors.some(d => d.spots.includes(s)) || !housed(x, z, home.name)) continue
    for (let far = 0.5, found = false; far < 30 && !found; far += 0.5) for (let k = 0; k < 24 && !found; k++) {
      const q = [x + far * Math.sin(k * Math.PI / 12), z - far * Math.cos(k * Math.PI / 12)] as const
      if (!covers(home, q[0], q[1], -0.3) || housed(...q, home.name) || solid.some(o => meet(o.at, { x: q[0], z: q[1], hu: 0.4, hv: 0.4, turn: 0 }))) continue
      spots[s] = [q[0], floorAt(home, ...q), q[1]]
      found = true
    }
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
  if (typeof told.at !== "string") { const at = pointIn(areas, told.at); start = { spot: null, at, area: areaOf({ areas, doors }, [at[0], at[1] + 0.1, at[2]]), facing } }
  else if (spots[told.at]) start = begin(told.at, facing)
  else if (!failed.has(told.at.split(".")[0]!)) refused.push(unknown("spot", told.at, Object.keys(spots), { at: "start", example: `start: "${scene.start.at}"` }))
  // Someone has to be able to get into each room, unless they begin in it.
  for (const p of Object.values(plans)) if (areas[p.name] && p.name !== start.area && !p.doors.length && !doors.some(d => d.of === p.name || d.to === p.name)) {
    const touching = Object.values(areas).filter(o => o.name !== p.name && typeof doorway(areas[p.name]!, o) !== "string").map(o => o.name)
    refuse(`areas.${p.name}`, `${p.name} has no doorway, so nobody can get in`, { valid: touching.map(n => `door_to: "${n}"`), example: write(p, p.hangs, [touching[0] ?? p.hangs[0]?.[1] ?? "ground"]) })
  }
  const look = place.look
  return {
    base: { ...(land ? { land: land.made } : {}), clear: scene.file === null ? clearings() : [], spots: Object.values(spots).flat(), scene: scene.file, own: scene.own ?? false, said: saidOf(scene.materials), hidden: [...(scene.hidden ?? [])], ...(place.clothBoxes ? { cloth_boxes: place.clothBoxes } : {}), outside: scene.outside ?? "", look: typeof look === "string" ? { from: look } : look ?? {}, start: start.at, cuts, boxes, lamps, gone: madeGone(gone), roofs, doorways: doors.map(d => ({ at: [d.at[0], d.at[1] + d.high / 2, d.at[2]], half: [d.wide / 2, d.high / 2, d.deep / 2], turn: d.heading })) },
    areas, doors, windows, surfaces, spots, standing: stands.filter(s => !gone.has(s)), gone: [...gone], start, refused,
  }
}
