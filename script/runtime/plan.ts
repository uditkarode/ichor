/** A labelled plan of a place from above, as shapes to draw and as text. North is up. */
import type { V3 } from "./host.js"
import { axes, inward, meet, outward, SIDES, slab, wrap } from "./flat.js"
import type { Rect, Side, Slab } from "./flat.js"
import type { Filled, Placed } from "./fill.js"
import { slabOf } from "./areas.js"
import type { AreaAt, Layout, PlaceFacts } from "./areas.js"
import { ELSEWHERE } from "./scenery.js"
import type { StandsAt } from "./scenery.js"
import type { Font } from "./ui.js"

/** Places are in pixels from the left and the top. */
export type Shape =
  | { readonly line: readonly number[]; readonly wide: number; readonly color: string }
  | { readonly fill: readonly number[]; readonly color: string }
  | { readonly circle: readonly [x: number, y: number, radius: number]; readonly color: string }
  /** `at` is the left end and the top of the line, `size` its height, and `wide` the room that is kept free for it. */
  | { readonly text: string; readonly at: readonly [left: number, top: number]; readonly size: number; readonly wide: number; readonly color: string }
export interface Plan { readonly shapes: readonly Shape[]; readonly text: string }
export interface PlanDef {
  readonly name: string
  readonly wide: number
  readonly high: number
  /** The area that has to be reached, when the caller knows it. */
  readonly goal?: string
  /** The areas to show. By default all that have something in them, and the new ones. */
  readonly areas?: readonly string[]
}

const INK = "#1f2430", FAINT = "#9aa0ab", PAPER = "#ffffff"
const FILL = { scene: "#eef0f3", room: "#fdf3e1", zone: "#e8f1fb", goal: "#dff3df" } as const
const LAND = { water: "#c3dff0", way: "#dccbb0", high: "#e2ead8" } as const
/** The features of a land that are drawn as ways. */
const WAYS = ["path", "road", "steps"]
const THING = { still: "#7d8fa8", loose: "#d99a4e", thin: "#c9d3df" } as const
/** What stands in the scene, and the names of that. */
const SCENERY = "#cdd6c4", SCENERY_NAME = "#6d7a5e"
const PEOPLE = ["#b3363e", "#7a3fa0", "#1d7f86", "#a35a12", "#3659b8"] as const
const FOOT = 34
const TEXT = 13
/** How wide a letter is beside its height, at most on average. */
const LETTER = 0.58

interface Box { x0: number; y0: number; x1: number; y1: number }
const hits = (a: Box, b: Box): boolean => a.x0 < b.x1 && a.x1 > b.x0 && a.y0 < b.y1 && a.y1 > b.y0
const covers = (a: AreaAt, x: number, z: number): boolean => { const [u, v] = inward(a.axes, x, z); return Math.abs(u) <= a.hu && Math.abs(v) <= a.hv }
const round = (n: number): number => Math.round(n * 10) / 10 || 0
const WINDS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"] as const
const wind = (heading: number): string => WINDS[((Math.round(heading / (Math.PI / 4)) % 8) + 8) % 8]!
const corners = (s: Slab): [number, number][] => { const a = axes(s.x, s.z, s.turn); return [outward(a, -s.hu, -s.hv), outward(a, s.hu, -s.hv), outward(a, s.hu, s.hv), outward(a, -s.hu, s.hv)] }

export function plan(place: PlaceFacts, level: Layout, filled: Filled, def: PlanDef): Plan {
  const things = Object.values(filled.things), puts = place.things
  const patrolOf = (p: Placed): readonly string[] => puts[p.name]?.where.patrol ?? []
  const used = new Set<string>([...(level.start.area ? [level.start.area] : []), ...(def.goal ? [def.goal] : [])])
  for (const p of things) { if (p.area) used.add(p.area); for (const s of patrolOf(p)) used.add(s.split(".")[0]!) }
  const shown = Object.values(level.areas).filter(a => def.areas ? def.areas.includes(a.name) || a.kind === "room" && def.areas.some(n => { const o = level.areas[n]; return o?.kind === "scene" && covers(o, a.axes.x, a.axes.z) }) : a.kind !== "scene" || used.has(a.name))
  const areas = (shown.length ? shown : Object.values(level.areas)).sort((a, b) => b.hu * b.hv - a.hu * a.hv)

  // What of the world is in the picture: areas, but of large ones only the part around what is there.
  let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity
  const include = (x: number, z: number, more: number): void => { x0 = Math.min(x0, x - more); x1 = Math.max(x1, x + more); z0 = Math.min(z0, z - more); z1 = Math.max(z1, z + more) }
  for (const a of areas) if (a.hu * a.hv < 60 || a.kind === "room" || def.areas?.includes(a.name) && level.standing.some(s => s.area === a.name)) for (const [x, z] of corners(slabOf(a))) include(x, z, 0.8)
  for (const p of things) if (!def.areas || areas.some(a => a.name === p.area)) include(p.at[0], p.at[2], 1.5)
  if (!def.areas) { include(filled.start.at[0], filled.start.at[2], 2); for (const p of things) for (const s of patrolOf(p)) { const at = filled.spots[s]; if (at) include(at[0], at[2], 1.5) } }
  if (x0 === Infinity) for (const a of areas) for (const [x, z] of corners(slabOf(a))) include(x, z, 0.8)
  const scale = Math.min(def.wide / (x1 - x0), (def.high - FOOT) / (z1 - z0))
  const left = (def.wide - (x1 - x0) * scale) / 2, top = (def.high - FOOT - (z1 - z0) * scale) / 2
  const px = (x: number, z: number): [number, number] => [round(left + (x - x0) * scale), round(top + (z - z0) * scale)]
  const paper: Box = { x0: 2, y0: 2, x1: def.wide - 2, y1: def.high - FOOT }

  const shapes: Shape[] = [{ fill: [0, 0, def.wide, 0, def.wide, def.high, 0, def.high], color: PAPER }]
  const line = (points: readonly (readonly [number, number])[], wide: number, color: string): void => { shapes.push({ line: points.flatMap(([x, z]) => px(x, z)), wide, color }) }
  const fill = (s: Slab, color: string): void => { shapes.push({ fill: corners(s).flatMap(([x, z]) => px(x, z)), color }) }
  const sideOf = (a: AreaAt, s: Side, from = -1, to = 1, out = 0): [number, number][] => {
    const along = s === "north" || s === "south", v = (s === "south" || s === "east" ? 1 : -1) * ((along ? a.hv : a.hu) + out), h = along ? a.hu : a.hv
    return along ? [outward(a.axes, from * h, v), outward(a.axes, to * h, v)] : [outward(a.axes, v, from * h), outward(a.axes, v, to * h)]
  }

  for (const a of areas) {
    const land = a.uneven?.along
    if (!land) { fill(slabOf(a), a.name === def.goal ? FILL.goal : a.uneven?.water != null ? LAND.water : FILL[a.kind]); continue }
    // A feature of a land has the shape of its line.
    const color = a.name === def.goal ? FILL.goal : a.uneven!.water !== null ? LAND.water : WAYS.includes(land.is) ? LAND.way : LAND.high
    if (land.line.length > 1) line(land.line, Math.max(land.half * 2 * scale, 2), color)
    else shapes.push({ circle: [...px(...land.line[0]!), land.half * scale], color })
  }
  for (const a of areas) if (!a.uneven?.along) for (const s of SIDES) {
    const wall = a.walls[s], along = 1 + (wall ? wall.thick / 2 / (s === "north" || s === "south" ? a.hu : a.hv) : 0)
    line(sideOf(a, s, -along, along, wall ? wall.thick / 2 : 0), wall ? Math.max(2, Math.min(wall.thick, 0.2) * scale) : 1, wall ? INK : FAINT)
  }
  for (const w of level.windows) { const a = level.areas[w.area]!, h = w.side === "north" || w.side === "south" ? a.hu : a.hv; if (areas.includes(a)) line(sideOf(a, w.side, (w.at - w.wide / 2) / h, (w.at + w.wide / 2) / h, 0.06), Math.max(2, 0.12 * scale), "#7fb4de") }
  for (const s of Object.values(level.surfaces)) if (areas.some(a => a.name === s.area)) for (const t of s.tops) fill(t, "#ddd2c0")
  // What of the scene stands there, a tree with the edge of its crown.
  const scenery = level.standing.filter(s => { const [x, y] = px(s.foot.x, s.foot.z); return (s.area === ELSEWHERE || areas.some(a => a.name === s.area)) && x > 0 && y > 0 && x < def.wide && y < def.high - FOOT })
  for (const s of scenery) fill({ ...s.foot, hu: Math.max(s.foot.hu, 2 / scale), hv: Math.max(s.foot.hv, 2 / scale) }, SCENERY)
  const doors = level.doors.filter(d => areas.some(a => a.name === d.of || a.name === d.to))
  for (const d of doors) {
    const a = axes(d.at[0], d.at[2], d.heading), r: Rect = { u0: -d.wide / 2, u1: d.wide / 2, v0: -d.deep / 2 - 0.03, v1: d.deep / 2 + 0.03 }
    fill(slab(a, r), "#f2b84b")
  }

  // Ways of those who patrol, below the things.
  const people = things.filter(p => p.person), taken: Box[] = [], covered: Box[] = []
  const colorOf = (p: Placed): string => PEOPLE[people.indexOf(p) % PEOPLE.length]!
  people.forEach((p, i) => {
    const stops = patrolOf(p).flatMap(s => filled.spots[s] ? [filled.spots[s]] : [])
    if (stops.length < 2) return
    const off = (i % 3 - 1) * 3 / scale
    stops.forEach((from, k) => {
      if (stops.length === 2 && k === 1) return
      const to = stops[(k + 1) % stops.length]!, far = Math.hypot(to[0] - from[0], to[2] - from[2])
      if (far < 0.1) return
      const dx = (to[0] - from[0]) / far, dz = (to[2] - from[2]) / far, at = (t: number): [number, number] => [from[0] + dx * t + dz * off, from[2] + dz * t - dx * off]
      const dash = 9 / scale
      for (let t = 0; t < far; t += 2 * dash) line([at(t), at(Math.min(t + dash, far))], 1.5, colorOf(p))
      const tip = at(far), h = 7 / scale
      line([[tip[0] - dx * h + dz * h * 0.6, tip[1] - dz * h - dx * h * 0.6], tip, [tip[0] - dx * h - dz * h * 0.6, tip[1] - dz * h + dx * h * 0.6]], 1.5, colorOf(p))
    })
  })

  // Things in the order of their height, so that what stands on others is in front.
  const boxOf = (points: readonly (readonly [number, number])[]): Box => { const q = points.map(([x, z]) => px(x, z)); return { x0: Math.min(...q.map(p => p[0])), y0: Math.min(...q.map(p => p[1])), x1: Math.max(...q.map(p => p[0])), y1: Math.max(...q.map(p => p[1])) } }
  const drawn = things.filter(p => { const [x, y] = px(p.at[0], p.at[2]); return x > 0 && y > 0 && x < def.wide && y < def.high - FOOT })
  const marks: { name: string; box: Box; color: string }[] = []
  for (const p of [...drawn].sort((a, b) => a.block.at[1] + a.block.half[1] - b.block.at[1] - b.block.half[1])) {
    const a = axes(p.block.at[0], p.block.at[2], p.heading)
    if (p.person) {
      const [x, y] = px(p.at[0], p.at[2]), r = Math.max(5, 0.25 * scale), nose = outward(a, 0, -0.25 - 8 / scale)
      line([[p.at[0], p.at[2]], nose], 3, colorOf(p))
      shapes.push({ circle: [x, y, r], color: colorOf(p) })
      marks.push({ name: p.name, box: { x0: x - r, y0: y - r, x1: x + r, y1: y + r }, color: colorOf(p) })
      continue
    }
    const least = 2.5 / scale, hu = Math.max(p.block.half[0], least), hv = Math.max(p.block.half[2], least), s = slab(a, { u0: -hu, u1: hu, v0: -hv, v1: hv })
    fill(s, THING[p.body])
    // The front edge, and a tick that points where it looks.
    line([outward(a, -hu, -hv), outward(a, hu, -hv)], 2, INK)
    line([outward(a, 0, -hv), outward(a, 0, -hv - 5 / scale)], 2, INK)
    marks.push({ name: p.name, box: boxOf(corners(s)), color: INK })
  }
  const start = px(filled.start.at[0], filled.start.at[2]), looks = axes(filled.start.at[0], filled.start.at[2], filled.start.heading)
  if (start[0] > 0 && start[1] > 0 && start[0] < def.wide && start[1] < def.high - FOOT) {
    line([[filled.start.at[0], filled.start.at[2]], outward(looks, 0, -16 / scale)], 3, "#2b8a3e")
    shapes.push({ circle: [start[0], start[1], 6], color: "#2b8a3e" })
    marks.push({ name: "start", box: { x0: start[0] - 6, y0: start[1] - 6, x1: start[0] + 6, y1: start[1] + 6 }, color: "#2b8a3e" })
  }
  covered.push(...marks.map(m => m.box))
  // Walls in short pieces, since one that is turned has a large box.
  for (const a of areas) for (const s of SIDES) {
    const wall = a.walls[s]
    if (!wall) continue
    const [from, to] = sideOf(a, s, -1, 1, wall.thick / 2).map(([x, z]) => px(x, z)) as [[number, number], [number, number]], half = Math.max(1, Math.min(wall.thick, 0.2) * scale / 2)
    const pieces = Math.ceil(Math.hypot(to[0] - from[0], to[1] - from[1]) / 12)
    for (let i = 0; i <= pieces; i++) { const x = from[0] + (to[0] - from[0]) * i / pieces, y = from[1] + (to[1] - from[1]) * i / pieces; covered.push({ x0: x - half, y0: y - half, x1: x + half, y1: y + half }) }
  }

  const write = (text: string, x: number, y: number, size: number, color: string): void => {
    const wide = round(text.length * size * LETTER)
    shapes.push({ text, at: [round(x), round(y)], size, wide, color })
    taken.push({ x0: x - 2, y0: y - 1, x1: x + wide + 2, y1: y + size + 1 })
  }
  const inside = (b: Box, of: Box): boolean => b.x0 >= of.x0 && b.y0 >= of.y0 && b.x1 <= of.x1 && b.y1 <= of.y1
  /** The first place without another label, and if there is one without a thing below it, that. */
  const label = (text: string, size: number, color: string, places: Iterable<readonly [x: number, y: number]>, clear: boolean): readonly [number, number] | null => {
    const wide = text.length * size * LETTER
    for (const strict of clear ? [true] : [true, false]) for (const p of places) {
      const b = { x0: p[0] - 2, y0: p[1] - 1, x1: p[0] + wide + 2, y1: p[1] + size + 1 }
      if (!inside(b, paper) || taken.some(t => hits(b, t)) || strict && covered.some(t => hits(b, t))) continue
      write(text, p[0], p[1], size, color)
      return p
    }
    return null
  }

  // Names of areas with their sizes: near their upper left corner, or further down and right where that is taken. They keep
  // away from the walls and from smaller areas as far as there is room.
  for (const d of doors) { const [x, y] = px(d.at[0], d.at[2]), r = d.wide / 2 * scale; covered.push({ x0: x - r, y0: y - r, x1: x + r, y1: y + r }) }
  const worldly = (text: string, [x, y]: readonly [number, number]): Slab => {
    const hu = text.length * TEXT * LETTER / 2 + 3, hv = TEXT / 2 + 3
    return { x: x0 + (x - 3 + hu - left) / scale, z: z0 + (y - 3 + hv - top) / scale, hu: hu / scale, hv: hv / scale, turn: 0 }
  }
  for (const a of [...areas].reverse()) {
    const text = `${a.name} ${round(2 * a.hu)} x ${round(2 * a.hv)} m${a.name === def.goal ? ", the goal" : ""}`, b = boxOf(corners(slabOf(a)))
    const box: Box = { x0: Math.max(b.x0, paper.x0), y0: Math.max(b.y0, paper.y0), x1: Math.min(b.x1, paper.x1), y1: Math.min(b.y1, paper.y1) }
    const places: [number, number][] = []
    for (let y = box.y0 + 5; y < box.y1 - 12; y += 9) for (let x = box.x0 + 6; x < Math.max(box.x1 - 20, box.x0 + 7); x += 24) places.push([x, y])
    places.sort((p, q) => p[1] - q[1] + (p[0] - q[0]) * 0.2)
    const smaller = areas.filter(o => o !== a && o.hu * o.hv < a.hu * a.hv).map(slabOf)
    // One place after the other, since the first that fits ends the search.
    const within = function* (t: string): Iterable<[number, number]> { for (const p of places) if (corners(worldly(t, p)).every(c => { const [u, v] = inward(a.axes, ...c); return Math.abs(u) < a.hu && Math.abs(v) < a.hv })) yield p }
    const apart = function* (t: string): Iterable<[number, number]> { for (const p of within(t)) { const s = worldly(t, p); if (!smaller.some(o => meet(s, o))) yield p } }
    const tries: [string, Iterable<[number, number]>, boolean][] = [[text, apart(text), true], [a.name, apart(a.name), true], [text, within(text), true], [a.name, within(a.name), true], [a.name, places, true], [a.name, places, false]]
    for (const [t, where, clear] of tries) if (label(t, TEXT, "#5a6270", where, clear)) break
  }
  /** The middle of a thing with room for its name, when nothing else is there. */
  const roomIn = (m: { name: string; box: Box }, wide: number, size: number): [number, number][] => {
    const { x0: l, y0: t, x1: r, y1: b } = m.box, at: [number, number] = [(l + r - wide) / 2, (t + b - size) / 2]
    const own = { x0: at[0] - 3, y0: at[1] - 3, x1: at[0] + wide + 3, y1: at[1] + size + 3 }
    return own.x0 >= l && own.x1 <= r && own.y0 >= t && own.y1 <= b && !marks.some(o => o.box !== m.box && hits(own, o.box)) ? [at] : []
  }
  // Names of things in them or beside them, and where they don't fit a number that the text explains.
  const numbers = new Map<string, number>()
  const near = (b: Box, wide: number, size: number, far: number): [number, number][] => {
    const cx = (b.x0 + b.x1) / 2, cy = (b.y0 + b.y1) / 2
    return [[cx - wide / 2, b.y1 + far], [cx - wide / 2, b.y0 - size - far], [b.x1 + far, cy - size / 2], [b.x0 - wide - far, cy - size / 2], [b.x1 + far, b.y1 + far], [b.x0 - wide - far, b.y1 + far], [b.x1 + far, b.y0 - size - far], [b.x0 - wide - far, b.y0 - size - far]]
  }
  for (const m of [...marks].sort((a, b) => a.box.y0 - b.box.y0 || a.box.x0 - b.box.x0)) {
    const size = TEXT - 1, wide = m.name.length * size * LETTER
    const own = roomIn(m, wide, size)[0]
    if (own && !taken.some(t => hits({ x0: own[0], y0: own[1], x1: own[0] + wide, y1: own[1] + size }, t))) { write(m.name, own[0], own[1], size, m.color); continue }
    if (label(m.name, size, m.color, [...near(m.box, wide, size, 3), ...near(m.box, wide, size, 9)], false)) continue
    numbers.set(m.name, numbers.size + 1)
    const text = String(numbers.size), w = text.length * size * LETTER, from: [number, number] = [(m.box.x0 + m.box.x1) / 2, (m.box.y0 + m.box.y1) / 2]
    if (label(text, size, m.color, near(m.box, w, size, 2), false)) continue
    for (let far = 12; far < 400; far += 12) {
      const p = label(text, size, m.color, near(m.box, w, size, far), false)
      if (p) { shapes.push({ line: [round(p[0] + w / 2), round(p[1] + size / 2), ...from], wide: 0.8, color: FAINT }); break }
    }
  }
  // What the scene has is named without its area where there is room, and the text has all of it.
  for (const s of scenery) { const b = boxOf(corners(s.foot)), text = s.name.split(".")[1]!; label(text, 10, SCENERY_NAME, near(b, text.length * 10 * LETTER, 10, 3), true) }
  // Doorways are named where there is still room.
  for (const d of doors) {
    const [x, y] = px(d.at[0], d.at[2]), text = d.spots[0]!
    label(text, 10, "#a8761a", near({ x0: x - 4, y0: y - 4, x1: x + 4, y1: y + 4 }, text.length * 10 * LETTER, 10, 6), true)
  }

  // North and a scale, below the picture.
  const base = def.high - FOOT / 2, meters = [0.5, 1, 2, 5, 10, 20, 50].find(m => m * scale >= 60) ?? 100
  shapes.push({ line: [0, def.high - FOOT, def.wide, def.high - FOOT], wide: 1, color: FAINT })
  shapes.push({ line: [16, base + 10, 16, base - 10], wide: 2, color: INK }, { fill: [16, base - 13, 11, base - 3, 21, base - 3], color: INK })
  shapes.push({ text: "north", at: [28, base - 7], size: TEXT, wide: round(5 * TEXT * LETTER), color: INK })
  const ruler = 90
  shapes.push({ line: [ruler, base - 4, ruler, base + 4, ruler + meters * scale, base + 4, ruler + meters * scale, base - 4].map(round), wide: 2, color: INK })
  shapes.push({ text: `${meters} m`, at: [round(ruler + meters * scale + 8), base - 7], size: TEXT, wide: round(`${meters} m`.length * TEXT * LETTER), color: INK })
  return { shapes, text: told(place, level, filled, def, numbers, scenery) }
}

const LINES = 60
/** The facts of the plan in at most 60 lines. */
function told(place: PlaceFacts, level: Layout, filled: Filled, def: PlanDef, numbers: ReadonlyMap<string, number>, scenery: readonly StandsAt[]): string {
  const puts = place.things, things = Object.values(filled.things)
  const at = (p: V3): string => `(${round(p[0])}, ${round(p[2])})`
  const head = [
    `${def.name}${place.base ? ` on ${place.base}` : ""}. Points are (x to the east, z to the south) in meters.`,
    `start: ${level.start.spot ?? ""} ${at(filled.start.at)}, looks ${wind(filled.start.heading)}`,
    ...(def.goal ? [`goal: ${def.goal}`] : []),
  ]
  const areas = Object.values(level.areas).map(a => {
    const turn = Math.round(a.axes.turn * 180 / Math.PI * 10) / 10, walls = SIDES.filter(s => a.walls[s]).length
    const doors = level.doors.flatMap(d => d.of === a.name || d.to === a.name ? [`${d.spots.find(s => s.startsWith(`${a.name}.`)) ?? d.spots[0]} to ${d.of === a.name ? d.to : d.of} ${at(d.at)} in the ${wind(wrap((d.of === a.name ? d.heading : d.heading + Math.PI) - a.axes.turn))}`] : [])
    return `${a.name}: ${a.kind === "scene" ? "" : `new ${a.kind}, `}${round(2 * a.hu)} x ${round(2 * a.hv)} m around ${at([a.axes.x, 0, a.axes.z])}${turn ? `, turned ${turn}°` : ""}${a.kind !== "room" && walls ? `, walls ${SIDES.filter(s => a.walls[s]).join(" ")}` : ""}${doors.length ? `; ${doors.join("; ")}` : ""}`
  })
  const item = (p: Placed): string => `${numbers.has(p.name) ? `${numbers.get(p.name)} ` : ""}${p.name}${p.kind === p.name ? "" : ` (${p.kind})`} ${p.on ? `on ${p.on}` : at(p.block.at)} faces ${wind(p.heading)}`
  const people = things.filter(p => p.person).map(p => { const way = puts[p.name]?.where.patrol ?? []; return `${item(p)}${p.area ? ` in ${p.area}` : ""}${way.length ? `, patrols ${way.join(" > ")}` : ""}` })
  const groups = new Map<string, string[]>()
  for (const p of things) if (!p.person) { const key = p.area ?? "elsewhere"; groups.set(key, [...groups.get(key) ?? [], item(p)]) }
  // One line for each area, since `without` takes them by these names.
  const there = [...new Set(scenery.map(s => s.area))].map(a => `of the scene ${a === ELSEWHERE ? a : `in ${a}`}: ${scenery.filter(s => s.area === a).map(s => `${s.name.split(".")[1]!} (${round(s.foot.x)}, ${round(s.foot.z)})`).join(" | ")}`)
  if (level.gone.length) there.push(`taken away: ${level.gone.map(s => s.name).join(" ")}`)
  const missing = Object.keys(puts).filter(n => !filled.things[n])
  // As many things to a line as it takes.
  for (let each = 1; ; each++) {
    const pack = (all: readonly string[], n: number): string[] => Array.from({ length: Math.ceil(all.length / n) }, (_, i) => `  ${all.slice(i * n, i * n + n).join(" | ")}`)
    const lines = [...head, "areas:", ...pack(areas, Math.ceil(each / 3)), ...(people.length ? ["characters:", ...pack(people, Math.ceil(each / 2))] : []), ...[...groups].flatMap(([area, list]) => [`things in ${area}:`, ...pack(list, each)]), ...there, ...(missing.length ? [`without a place: ${missing.join(", ")}`] : [])]
    if (lines.length <= LINES) return lines.join("\n")
  }
}

/** A part of the picture for pkg/interface/draw.blood: an area, a disc or letters. */
export type Part =
  | { readonly color: number; readonly area: readonly number[] }
  | { readonly color: number; readonly disc: readonly [x: number, y: number, radius: number] }
  | { readonly color: number; readonly letters: readonly number[]; readonly size: number; readonly line: number }

/** The shapes of a plan as parts, with each piece of a line as an area and each letter where it begins. */
export function partsOf(shapes: readonly Shape[], font: Font): Part[] {
  return shapes.flatMap((s): Part[] => {
    const color = parseInt(s.color.slice(1), 16)
    if ("fill" in s) return [{ color, area: s.fill }]
    if ("circle" in s) return [{ color, disc: s.circle }]
    if ("text" in s) {
      let from = s.at[0]
      const letters = [...s.text].flatMap(c => {
        const code = c.codePointAt(0)!, at = from
        from += (font.widths[code] ?? font.em * 0.6) / font.em * s.size
        return [code, round(at)]
      })
      return [{ color, letters, size: s.size, line: round(s.at[1] + s.size * 0.86) }]
    }
    // The ends go on by half of the width, so that corners are closed.
    return Array.from({ length: s.line.length / 2 - 1 }, (_, i): Part => {
      const [x0, y0, x1, y1] = s.line.slice(i * 2, i * 2 + 4) as [number, number, number, number]
      const long = Math.hypot(x1 - x0, y1 - y0) || 1, u = (x1 - x0) / long * s.wide / 2, v = (y1 - y0) / long * s.wide / 2
      return { color, area: [x0 - u + v, y0 - v - u, x1 + u + v, y1 + v - u, x1 + u - v, y1 + v + u, x0 - u - v, y0 - v + u] }
    })
  })
}
