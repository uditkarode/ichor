/** Tests of what works out places: areas.ts, fill.ts, questions.ts and plan.ts. pkg/script/level_tests.blood runs them. */
import { engine } from "./boxes.js"
import type { Boxes } from "./boxes.js"
import { areaOf, base, isIn, pointIn, names, slabOf } from "../runtime/areas.js"
import type { AreaFacts, Layout, PlaceFacts, PutFacts, Scene, WhereFacts } from "../runtime/areas.js"
import { fill } from "../runtime/fill.js"
import type { Filled, KindFacts, Placed } from "../runtime/fill.js"
import { axes, inward, meet, outward, slab, wrap } from "../runtime/flat.js"
import type { Slab } from "../runtime/flat.js"
import type { Block, V3 } from "../runtime/host.js"
import { host } from "../runtime/host.js"
import type { AskLand, LandFacts } from "../runtime/land.js"
import type { LandMade } from "../runtime/handover.js"
import { knownPlaces, levelOf } from "../runtime/level.js"
import type { Files, KindDef, PlaceDef } from "../runtime/defs.js"
import { plan } from "../runtime/plan.js"
import { questions } from "../runtime/questions.js"
import { Refusal } from "../runtime/refusal.js"
import { scenes as real } from "../bases/all.js"
import { removable } from "../runtime/scenery.js"
import { solidsOf } from "../runtime/solids.js"

const wrong: string[] = []
let now = ""
const say = (what: string): void => { wrong.push(`${now}: ${what}`) }
const holds = (fact: boolean, what: string): void => { if (!fact) say(what) }
const near = (got: number, expected: number, what: string, slack = 0.011): void => { if (!(Math.abs(got - expected) <= slack)) say(`${what} is ${got}, not ${expected}`) }
const tests: { name: string; run: () => void }[] = []
const test = (name: string, run: () => void): void => { tests.push({ name, run }) }

// --- A scene of boxes: a hall that is turned by 20 degrees, with a doorway to a yard, and a counter along its east wall

const TURN = 20 * Math.PI / 180, hall = axes(0, 0, TURN)
const wall = (u0: number, u1: number, v0: number, v1: number, y0 = 0, y1 = 3): Block => { const s = slab(hall, { u0, u1, v0, v1 }); return { at: [s.x, (y0 + y1) / 2, s.z], half: [s.hu, (y1 - y0) / 2, s.hv], turn: TURN } }
const WALLS: Block[] = [
  wall(-5.2, 5.2, -4.2, -4), wall(5, 5.2, -4, 4), wall(-5.2, -5, -4, 4), wall(-5.2, -0.5, 4, 4.2), wall(0.5, 5.2, 4, 4.2), wall(-0.5, 0.5, 4, 4.2, 2.1),
  wall(-5.2, 5.2, -4.2, 4.2, 3, 3.1), wall(3.2, 3.8, -3, 0, 0, 1),
]
const scenes: Record<string, Scene> = {
  hall: {
    file: "hall.gltf", about: "A hall for tests.", start: { at: "yard.middle", facing: "hall" },
    frames: { hall: { at: [0, 0], turn: 20 } },
    areas: {
      hall: {
        frame: "hall", from: [-5, -4], to: [5, 4], floor: 0, height: 3, spots: { stage: [-3, -2] },
        walls: { north: { thick: 0.2, doors: [[-4, 4]] }, east: { thick: 0.2, doors: [[-3, 3]] }, south: { thick: 0.2 }, west: { thick: 0.2, doors: [[-3, 3]] } },
      },
      yard: { from: [-8, 7], to: [8, 15], floor: 0 },
    },
    doorways: { entrance: { of: "hall", to: "yard", frame: "hall", at: [0, 4.1], facing: 180, wide: 1, high: 2.1, deep: [0.1, 0.1] } },
    surfaces: { "hall.counter": { area: "hall", frame: "hall", height: 1, tops: [[3.5, -1.5]], size: [0.6, 3], facing: -90 } },
    solid: { "the shed": { from: [-14, -14], to: [-9, -9] } },
  },
}

const box = (w: number, h: number, d: number, more: Partial<KindFacts> = {}): KindFacts => ({ person: false, model: "", size: [w, h, d], body: "still", use: false, stands: "floor", ...more })
const man: KindFacts = { person: true, model: "", body: "still", use: false }
const KINDS: Record<string, KindFacts> = {
  safe: box(0.6, 0.9, 0.6, { use: true }), desk: box(1.4, 0.75, 0.7, { use: true }), chair: box(0.45, 0.9, 0.45), shelf: box(1, 2, 0.35), crate: box(0.5, 0.5, 0.5), wide: box(2.6, 1, 0.5),
  lamp: box(0.2, 0.4, 0.2), key: box(0.08, 0.02, 0.04, { use: true, body: "loose", weight: 0.1 }), book: box(0.3, 0.04, 0.22, { body: "loose", weight: 0.6 }), rug: box(2, 0.01, 1.4, { body: "thin", stands: "rug" }), bed: box(2, 0.5, 1), painting: box(0.8, 0.6, 0.04, { stands: "wall" }), dial: box(0.2, 0.4, 0.2, { stands: "wall" }), chandelier: box(0.8, 0.5, 0.8, { stands: "ceiling" }), thing: { person: false, model: "", size: [0.5, 0.5, 0.5], body: "still", use: false },
  door: box(0.88, 2.05, 0.05, { use: true, hinge: "left" }), gate: box(1.6, 2.05, 0.05), tower: box(0.6, 3.4, 0.6), model: { person: false, model: "statue", body: "still", use: false, stands: "floor" },
  open_safe: box(0.62, 0.8, 0.56, { use: true, top: 0.4 }), safe_door: box(0.6, 0.78, 0.07, { hinge: "right" }), guard: man, guest: man,
}
/** A house as one model: a floor, a roof, and four walls that share their corners, with a gap in the one to the front. */
const HOUSE = solidsOf([
  { box: [5, 0.04, 4] }, { box: [5, 0.1, 4], at: [0, 2.6, 0] }, { box: [5, 2.6, 0.15], at: [0, 0, 1.92] }, { box: [0.15, 2.6, 4], at: [-2.42, 0, 0] }, { box: [0.15, 2.6, 4], at: [2.42, 0, 0] },
  { outline: [[-2.5, 0], [2.5, 0], [2.5, 2.6], [-2.5, 2.6]], holes: [[[-0.6, 0], [0.6, 0], [0.6, 2.1], [-0.6, 2.1]]], depth: 0.15, at: [0, 0, -1.92] },
], [5, 2.7, 4])
KINDS["house"] = box(5, 2.7, 4, { model: "house", inside: "room", parts: () => HOUSE })
KINDS["closed_house"] = box(5, 2.7, 4, { model: "closed_house", parts: () => HOUSE })
KINDS["rack"] = box(1, 1.8, 0.5, { model: "rack", parts: () => solidsOf([{ box: [1, 0.05, 0.5] }, { box: [1, 0.05, 0.5], at: [0, 0.9, 0] }, { box: [1, 0.05, 0.5], at: [0, 1.75, 0] }, { box: [0.05, 1.8, 0.5], at: [-0.475, 0, 0] }, { box: [0.05, 1.8, 0.5], at: [0.475, 0, 0] }], [1, 1.8, 0.5]) })
KINDS["long_wall"] = box(5, 2.6, 0.2, { joins: true })
KINDS["slab"] = box(5, 0.04, 4, { body: "thin", stands: "rug" })
const SIZES: Record<string, V3> = { statue: [0.5, 1.7, 0.4] }
const put = (kind: string, where: PutFacts["where"]): PutFacts => ({ put: kind, where })
const room = (size: string, how: object = {}): AreaFacts => ({ room: size, ...how })
const zone = (from: [number, number], to: [number, number], spots: Record<string, [number, number]> = {}): AreaFacts => ({ zone: true, from, to, spots })

interface Made { place: PlaceFacts; level: Layout; filled: Filled; refused: Refusal[]; host: Boxes; at(name: string): Placed }
/** The engines of what was built already, since most tests are in the same room. */
const built = new Map<string, Boxes>()
function make(place: PlaceFacts): Made {
  const level = base(place, scenes), key = JSON.stringify(level.base), host = built.get(key) ?? engine(level.base, place.base ? WALLS : [], [], SIZES)
  built.set(key, host)
  const filled = fill(place, level, KINDS, host)
  return { place, level, filled, refused: [...level.refused, ...filled.refused], host, at: n => { const p = filled.things[n]; if (!p) throw new Error(`${n} has no place: ${filled.refused.map(r => r.why).join("; ")}`); return p } }
}
const solid = (b: Block): Slab => ({ x: b.at[0], z: b.at[2], hu: b.half[0], hv: b.half[2], turn: b.turn })
const stacked = (m: Made, a: Placed, b: Placed): boolean => { for (let p: Placed | undefined = a; p?.on; p = m.filled.things[p.on]) if (p.on === b.name) return true; return false }

/** What has to be true for every place without a refusal. */
function sound(m: Made): Made {
  for (const r of m.refused) say(`refused: ${r.why}`)
  const things = Object.values(m.filled.things)
  for (const p of things) {
    const a = m.level.areas[p.area ?? ""], fills = m.place.things[p.name]!.where.fills !== undefined
    if (!a) { say(`${p.name} is in no area`); continue }
    if (!fills && m.host.overlaps({ ...p.block, at: [p.block.at[0], p.block.at[1] + (KINDS[p.kind]!.stands === "ceiling" ? 0 : 0.02), p.block.at[2]], half: [p.block.half[0] - 0.01, p.block.half[1] - 0.015 > 0 ? p.block.half[1] - 0.015 : 0.001, p.block.half[2] - 0.01] }).length) say(`${p.name} cuts into a wall`)
    for (const o of things) {
      if (o.name <= p.name || Math.abs(o.block.at[1] - p.block.at[1]) > o.block.half[1] + p.block.half[1] - 0.02 || !meet(solid(o.block), solid(p.block), 0.006)) continue
      if (!stacked(m, o, p) && !stacked(m, p, o) && o.body !== "thin" && p.body !== "thin") say(`${p.name} cuts into ${o.name}`)
    }
  }
  // With all things in place someone still gets everywhere. Doors count as open.
  const still = things.filter(p => !p.person && p.body === "still" && m.place.things[p.name]!.where.fills === undefined)
  const after = engine(m.level.base, m.place.base ? WALLS : [], still.map(p => p.block))
  const reach = (x: number, z: number, what: string): void => { if (after.open(x, z) === null) say(`nobody gets to ${what} any more`) }
  reach(m.filled.start.at[0], m.filled.start.at[2], "the start")
  for (const p of things) {
    if (p.person) reach(p.at[0], p.at[2], p.name)
    else if (p.front && KINDS[p.kind]!.use) reach(p.front[0], p.front[2], `the front of ${p.name}`)
    for (const s of m.place.things[p.name]!.where.patrol ?? []) reach(m.filled.spots[s]![0], m.filled.spots[s]![2], s)
  }
  return m
}
const inRoom = (things: Record<string, PutFacts>, size = "6x5 m"): PlaceFacts => ({ areas: { hall: room(size) }, things, start: "hall.middle" })
const inHall = (things: Record<string, PutFacts>): PlaceFacts => ({ base: "hall", things, start: "yard.middle" })
/** The same things in a new room and in the turned hall of the scene. */
const both = (things: Record<string, PutFacts>, check: (m: Made) => void): void => { const name = now; for (const p of [inRoom(things, "10x8 m"), inHall(things)]) { now = `${name}, ${p.base ?? "a new room"}`; check(sound(make(p))) } }
/** Where a thing is along the axes of its area: its edges to the east and south of the middle. */
const edges = (m: Made, name: string, area = "hall"): { u: number; v: number; u0: number; u1: number; v0: number; v1: number; heading: number } => {
  const p = m.at(name), a = m.level.areas[area]!, [u, v] = inward(a.axes, p.block.at[0], p.block.at[2]), t = p.block.turn - a.axes.turn, c = Math.abs(Math.cos(t)), s = Math.abs(Math.sin(t))
  const hu = p.block.half[0] * c + p.block.half[2] * s, hv = p.block.half[0] * s + p.block.half[2] * c
  return { u, v, u0: u - hu, u1: u + hu, v0: v - hv, v1: v + hv, heading: Math.round(wrap(p.heading - a.axes.turn) * 180 / Math.PI) }
}
/** Turns an example of a refusal into a put. */
const read = (example: string): [name: string, kind: string, where: WhereFacts] | null => {
  const m = /^(\w+): put\("(\w+)", (\{.*\})\)$/.exec(example)
  return m && [m[1]!, m[2]!, JSON.parse(m[3]!.replace(/([{,] ?)(\w+):/g, "$1\"$2\":")) as WhereFacts]
}
/** The place is refused with these words, and with its example in place of the wrong put that is over. */
function refuses(place: PlaceFacts, at: string, ...words: string[]): void {
  const m = make(place), r = m.refused.find(r => r.more.at === at)
  if (!r) { say(`${at} is not refused, but ${m.refused.map(r => `${r.more.at}: ${r.why}`).join("; ") || "all is fine"}`); return }
  const all = [r.why, ...(r.more.valid ?? [])].join(" | ")
  for (const w of words) if (!all.includes(w)) say(`"${w}" is not in "${all}"`)
  if (at.startsWith("things.") && r.more.example) {
    const e = read(r.more.example)
    if (/^\w+: room\(/.test(r.more.example)) return
    if (!e) say(`the example can't be read: ${r.more.example}`)
    else if (e[0] !== at.slice(7)) return
    else { const left = make({ ...place, things: { ...place.things, [e[0]]: put(e[1], e[2]) } }).refused.filter(r => r.more.at === at); if (left.length) say(`the example ${r.more.example} is refused too: ${left[0]!.why}`) }
  }
}

// --- Areas

test("a new room", () => {
  const { level, refused } = make({ areas: { office: room("4x3 m", { windows: ["north"] }) }, things: {}, start: "office" })
  const a = level.areas["office"]!
  holds(refused.length === 0, refused.map(r => r.why).join("; "))
  near(a.hu * 2, 4, "its width"); near(a.hv * 2, 3, "its depth"); near(a.height ?? 0, 2.8, "its height")
  holds(level.base.lamps.length > 0 && level.base.boxes.length >= 6, "it has walls and a lamp")
  holds(["office", "office.middle", "office.north", "office.west"].every(s => level.spots[s]), "it has spots")
})
test("what a room is made of", () => {
  const mossy: PlaceFacts = { areas: { cellar: room("4x3 m", { floor: "moss", walls: "#445533" }) }, things: {}, start: "cellar" }
  const { refused, base: b } = base(mossy, scenes, ["moss"])
  holds(refused.length === 0 && b.boxes.some(x => x.material === "moss"), "a room can have a material of the game")
  holds(b.cuts.some(c => c.at[1] - c.half[1] < -0.05 && c.half[0] > 1.9), "the ground is taken away where its floor is")
  refuses(mossy, "areas.cellar", "moss", "plaster")
})
test("rooms on rooms, and on a turned hall", () => {
  const { level, refused, filled } = make({ base: "hall", areas: { office: room("4x3 m", { north_of: "hall", door_to: "hall" }), store: room("2.5x2.5 m", { east_of: "office", door_to: "office" }) }, things: { safe: put("safe", { in: "store" }) }, start: "yard.middle" })
  holds(refused.length === 0, refused.map(r => r.why).join("; "))
  const office = level.areas["office"]!, store = level.areas["store"]!, d = level.doors.find(d => d.spots.includes("office.door"))!
  near(office.axes.turn, TURN, "the turn of the office"); near(store.axes.turn, TURN, "the turn of the store")
  const [, v] = inward(hall, office.axes.x, office.axes.z)
  near(v, -4 - 0.2 - 1.5, "the office north of the hall", 0.13)
  near(d.wide, 0.9, "the doorway's width"); near(d.high, 2.1, "the doorway's height")
  holds(level.base.cuts.length > 0, "the doorway is cut into the wall of the hall")
  holds(filled.things["safe"]?.area === "store", "a thing gets into the last room")
  sound(make({ base: "hall", areas: { store: room("2.5x2.5 m", { east_of: "hall", door_to: "hall" }), den: room("3x3 m", { west_of: "hall", door_to: "hall" }) }, things: { safe: put("safe", { in: "store" }), desk: put("desk", { in: "den" }) }, start: "yard.middle" }))
})
test("what is wrong with areas", () => {
  const on = (areas: Record<string, AreaFacts>, start = "yard.middle"): PlaceFacts => ({ base: "hall", areas, things: {}, start })
  refuses(on({ office: room("4x3 m", { north_of: "hal", door_to: "hall" }) }), "areas.office", "hall")
  refuses(on({ office: room("4x3 m", { north_of: "hall", door_to: "yard" }) }), "areas.office", "touch", "door_to: \"hall\"")
  refuses(on({ office: room("4x3 m", { north_of: "hall" }) }), "areas.office", "no doorway")
  refuses(on({ a: room("8x3 m", { north_of: "hall", door_to: "hall" }), b: room("8x4 m", { north_of: "hall", door_to: "hall" }) }), "areas.b", "no room for b")
  refuses(on({ a: room("12x14 m", { west_of: "hall", door_to: "hall", shift: 0 }) }), "areas.a", "the shed")
  refuses(on({ a: room("3x3 m", { north_of: "b", door_to: "b" }), b: room("3x3 m", { north_of: "a", door_to: "a" }) }), "areas.a", "hangs on")
  refuses(on({ office: room("0.5x3 m", { north_of: "hall", door_to: "hall" }) }), "areas.office", "no size")
  refuses(on({ hall: room("4x3 m", { north_of: "hall", door_to: "hall" }) }), "areas.hall", "already")
  refuses(on({ nook: zone([0, 8], [0.1, 9]) }), "areas.nook", "only")
  refuses(on({ nook: zone([0, 8], [2, 10], { seat: [5, 9] }) }), "areas.nook", "seat")
  refuses(on({}, "yard.midle"), "start", "yard.middle")
  refuses({ base: "hal", things: {}, start: "ground" }, "base", "hall")
  holds(make(on({ office: room("4x3 m", { north_of: "hal" }), nook: zone([0, 8], [0.1, 9]) }, "nowhere")).refused.length === 3, "all is told at once")
})
test("zones and where a point is", () => {
  const { level } = make({ base: "hall", areas: { nook: zone([-2, 9], [2, 12], { seat: [1, 10] }), office: room("4x3 m", { north_of: "hall", door_to: "hall" }) }, things: {}, start: "yard.east" })
  holds(areaOf(level, [0, 0.1, 10]) === "nook", "the smallest area counts")
  holds(isIn(level, [0, 0.1, 10], "yard"), "what is in a zone is also in the area below it")
  holds(areaOf(level, [0, 0.1, 0]) === "hall" && areaOf(level, [40, 0.1, 0]) === null, "the hall, and nowhere")
  holds(areaOf(level, level.spots["office"]!) === "office", "a new room")
  near(level.spots["nook.seat"]![0], 1, "a spot of a zone")
})
test("names", () => {
  const n = names({ base: "hall", areas: { office: room("4x3 m", { door_to: ["hall", "yard"] }), nook: zone([0, 8], [2, 10], { seat: [1, 9] }) } }, scenes)
  holds(["door", "door_to_hall", "middle"].every(s => n.areas["office"]!.includes(s)), `the office has ${n.areas["office"]!.join(" ")}`)
  holds(n.areas["nook"]!.includes("seat") && n.areas["hall"]!.includes("stage") && n.areas["hall"]!.includes("entrance") && n.surfaces.includes("hall.counter"), "spots and surfaces of the scene")
})

// --- Relations

test("against each wall", () => both({ n: put("safe", { in: "hall", against: "north" }), e: put("shelf", { in: "hall", against: "east" }), s: put("safe", { in: "hall", against: "south", shift: 2.5 }), w: put("desk", { in: "hall", against: "west" }) }, m => {
  const [n, e, s, w] = [edges(m, "n"), edges(m, "e"), edges(m, "s"), edges(m, "w")]
  near(n.v0, -4, "north"); near(e.u1, 5, "east"); near(s.v1, 4, "south"); near(w.u0, -5, "west")
  holds(Math.abs(n.heading) === 180 && e.heading === -90 && Math.abs(s.heading) === 0 && w.heading === 90, `fronts look away from the walls: ${n.heading} ${e.heading} ${s.heading} ${w.heading}`)
  // To the right as one faces the south wall is west.
  near(s.u, -2.5, "shift")
}))
test("shift, gap and height along a wall", () => both({ a: put("crate", { in: "hall", against: "north", shift: 1.5 }), b: put("crate", { in: "hall", against: "north", shift: -1.5, gap: 0.3 }), p: put("painting", { in: "hall", against: "west", height: 1.4 }), under: put("crate", { in: "hall", against: "west" }) }, m => {
  near(edges(m, "a").u, 1.5, "shift to the right"); near(edges(m, "b").u, -1.5, "shift to the left"); near(edges(m, "b").v0, -3.7, "gap")
  near(m.at("p").block.at[1] - 0.3, 1.4, "height"); near(edges(m, "p").u0, -5, "the wall behind the painting")
}))
test("corners", () => both({ a: put("crate", { in: "hall", corner: "north_east" }), b: put("crate", { in: "hall", corner: "south_east" }), c: put("crate", { in: "hall", corner: "south_west" }), d: put("crate", { in: "hall", corner: "north_west" }) }, m => {
  for (const [n, u, v] of [["a", 1, -1], ["b", 1, 1], ["c", -1, 1], ["d", -1, -1]] as const) { const e = edges(m, n); near(u > 0 ? e.u1 : -e.u0, 5, `${n} to its side`); near(v > 0 ? e.v1 : -e.v0, 4, `${n} up or down`) }
}))
test("next to something, on each side", () => {
  for (const [side, u, v] of [["left", 1, 0], ["right", -1, 0], ["front", 0, 1], ["west", -1, 0], ["east", 1, 0], ["south", 0, 1]] as const) {
    now = `next to something, ${side}`
    both({ shelf: put("shelf", { in: "hall", against: "north" }), it: put("crate", { next_to: "shelf", side }) }, m => {
      const a = edges(m, "shelf"), b = edges(m, "it")
      // The shelf looks south, and its left and right are those of who faces it.
      holds(u === 0 || (side === "left" ? b.u < a.u0 : side === "right" ? b.u > a.u1 : u > 0 ? b.u > a.u1 : b.u < a.u0), `${side}: ${b.u.toFixed(2)} beside ${a.u0.toFixed(2)} to ${a.u1.toFixed(2)}`)
      holds(v === 0 || b.v0 > a.v1 - 0.01, `${side}: in front`)
    })
  }
  now = "a gap"
  both({ shelf: put("shelf", { in: "hall", against: "north" }), it: put("crate", { next_to: "shelf", side: "left", gap: 0.6 }), row: put("shelf", { next_to: "shelf", side: "right", against: "north" }) }, m => {
    near(edges(m, "shelf").u0 - edges(m, "it").u1, 0.6, "the gap")
    near(edges(m, "row").v0, -4, "its neighbor is at the wall too"); holds(edges(m, "row").u0 >= edges(m, "shelf").u1 - 0.01, "to the right")
  })
  now = "a chair before a desk"
  both({ desk: put("desk", { in: "hall", against: "west" }), chair: put("chair", { next_to: "desk", side: "front" }) }, m => { holds(edges(m, "chair").heading === -90, `it looks at the desk: ${edges(m, "chair").heading}`); near(edges(m, "chair").v, edges(m, "desk").v, "in its middle", 0.35) })
})
test("next to a spot and a doorway", () => {
  const m = sound(make(inHall({ a: put("crate", { next_to: "hall.stage" }), b: put("crate", { next_to: "hall.entrance" }), c: put("crate", { next_to: "hall.counter", side: "front" }) })))
  const a = edges(m, "a"), b = edges(m, "b"), c = edges(m, "c")
  holds(Math.hypot(a.u + 3, a.v + 2) < 1.6, "near the stage"); holds(Math.abs(b.u) < 3 && b.v > 2.5, `near the entrance: ${b.u} ${b.v}`); holds(c.u1 < 3.21 && c.u1 > 2.8, "before the counter")
})
test("on things and surfaces", () => {
  const m = sound(make(inHall({
    desk: put("desk", { in: "hall", against: "west" }), lamp: put("lamp", { on: "desk" }), key: put("key", { on: "desk", next_to: "lamp", side: "left" }), book: put("book", { on: "desk", shift: 0.5 }),
    a: put("lamp", { on: "hall.counter" }), b: put("book", { on: "hall.counter", shift: 1 }), c: put("key", { on: "hall.counter" }), d: put("key", { on: "hall.counter" }), top: put("key", { on: "book" }),
  })))
  near(m.at("lamp").at[1], 0.75, "the lamp's height"); near(m.at("a").at[1], 1, "the counter's height"); near(m.at("top").at[1], 0.79, "on what is on something")
  // The desk looks east, so the right of who faces it is north.
  near(edges(m, "book").v - edges(m, "desk").v, -0.5, "shift to the right"); holds(edges(m, "key").v > edges(m, "lamp").v, "left of the lamp")
  near(edges(m, "b").v, -0.5, "shift along the counter, which looks west")
  holds(m.at("lamp").area === "hall" && m.at("lamp").on === "desk", "it is in the area of the desk")
})
test("inside what is open, and its door", () => both({ safe: put("open_safe", { in: "hall", against: "north" }), door: put("safe_door", { next_to: "safe", side: "front", gap: 0 }), book: put("book", { on: "safe" }), crate: put("crate", { next_to: "safe" }), shelf: put("shelf", { in: "hall", against: "north" }) }, m => {
  near(m.at("book").at[1], 0.4, "on the shelf of the safe"); near(edges(m, "door").v0, edges(m, "safe").v1, "the door is flush")
  const d = edges(m, "door")
  for (const n of ["crate", "shelf"]) { const c = edges(m, n); holds(c.v0 > d.v1 + 0.59 || c.v1 < d.v1 + 0.01 || c.u1 < d.u0 - 0.29 && c.u0 < d.u0 || c.u0 > d.u1 + 0.29, `${n} leaves room for the door`) }
}))
test("beside what hangs on a wall", () => both({ painting: put("painting", { in: "hall", against: "north", height: 1.4 }), dial: put("dial", { next_to: "painting", side: "right" }), low: put("lamp", { next_to: "painting", side: "left", height: 0.5 }), chair: put("chair", { next_to: "painting", side: "front" }) }, m => {
  near(m.at("dial").block.at[1], m.at("painting").block.at[1], "the middle of the dial")
  near(m.at("low").block.at[1] - m.at("low").block.half[1], m.level.areas["hall"]!.floor + 0.5, "the lamp with a height")
  near(m.at("chair").block.at[1] - m.at("chair").block.half[1], m.level.areas["hall"]!.floor, "the chair stands on the floor")
}))
test("where something stands is what its kind says", () => {
  both({ a: put("painting", { in: "hall", height: 1.5 }), b: put("chandelier", { in: "hall" }), carpet: put("rug", { in: "hall" }), desk: put("desk", { in: "hall" }) }, m => {
    const { floor, height } = m.level.areas["hall"]!, a = m.at("a"), b = edges(m, "b")
    holds(a.walled, "the painting is at a wall"); near(a.block.at[1] - a.block.half[1], floor + 1.5, "its height")
    near(m.at("b").block.at[1] + m.at("b").block.half[1], floor + height!, "the chandelier hangs from the ceiling"); holds(Math.hypot(b.u, b.v) < 0.3, `it hangs in the middle, and not at ${b.u}, ${b.v}`)
    holds(m.at("desk").walled, "the desk stands along a wall")
  })
  const asks = (things: Record<string, PutFacts>, at: string, ...words: string[]): void => {
    const { refused } = make(inRoom(things)), r = refused.find(r => r.more.at === at), all = `${r?.why} | ${r?.more.valid?.join(" | ")} | ${r?.more.example}`
    for (const w of words) if (!all.includes(w)) say(`"${w}" is not in "${all}", of ${refused.map(r => r.more.at).join()}`)
    holds(refused.length === 1, `${refused.length} are refused`)
  }
  asks({ it: put("painting", { in: "hall" }) }, "things.it", "nobody says at which height", "height: 1.5")
  asks({ it: put("thing", { in: "hall" }), other: put("thing", { in: "hall" }) }, "kinds/thing", "it is put anywhere in hall", 'stands: "floor"', 'stands: "wall"', 'stands: "ceiling"', 'stands: "rug"')
  asks({ a: put("painting", { in: "hall", against: "north", height: 1.4 }), it: put("thing", { next_to: "a" }) }, "kinds/thing", "beside a, which hangs", "`stands`")
  holds(make(inHall({ it: put("chandelier", { in: "yard" }) })).refused.some(r => r.why.includes("yard has none")), "nothing hangs from the sky")
  for (const at of [put("thing", { at: "hall.middle" }), put("thing", { in: "hall", against: "north" }), put("thing", { in: "hall", corner: "north_west" })]) holds(make(inRoom({ it: at })).refused.length === 0, "a place that says where needs no more")
})
test("nobody is in a hollow model that does not say so", () => {
  const field = (kind: string, start: PlaceFacts["start"], things: Record<string, PutFacts> = {}): string => make({ areas: { site: zone([-6, -6], [6, 6]) }, things: { house: put(kind, { at: [0, 0, 0], facing: "north" }), ...things }, start }).refused.map(r => r.why).join("; ")
  const outside = { at: [0, 0, -4] as V3 }, guard = { guard: put("guard", { at: [1, 0, -0.6] }) }
  holds(field("closed_house", { at: [0, 0, 0] }).includes('inside: "room"'), "the start in it")
  holds(field("house", outside, guard) === "", field("house", outside, guard))
  holds(field("closed_house", outside) === "", "by itself it is fine")
})
test("a doorway belongs to the area on each side", () => {
  const { level } = sound(make({ areas: { hall: room("6x5 m"), office: room("3x3 m", { east_of: "hall", door_to: "hall" }) }, things: {}, start: "hall" })), d = level.doors[0]!
  const [x, y, z] = d.at
  for (const [dx, name] of [[-0.05, "hall"], [0.05, "office"]] as const) {
    holds(areaOf(level, [x + dx, y + 0.1, z]) === name, `${dx} m to the east of its middle is in ${areaOf(level, [x + dx, y + 0.1, z])}`)
    holds(isIn(level, [x + dx, y + 0.1, z], name) && !isIn(level, [x + dx, y + 0.1, z], name === "hall" ? "office" : "hall"), `it is in ${name} alone`)
  }
})
test("what goes into a refused room is not told about", () => {
  const { refused } = make({ base: "hall", areas: { shop: room("4x3 m", { north_of: "hall", south_of: "hall", door_to: "hall" }) }, things: { desk: put("desk", { in: "shop" }), lamp: put("lamp", { on: "desk" }), chair: put("chair", { next_to: "lamp" }) }, start: "yard.middle" })
  holds(refused.length === 1 && refused[0]!.more.at === "areas.shop", refused.map(r => r.why).join("; "))
})
test("at spots and points", () => {
  const m = sound(make(inHall({ a: put("crate", { at: "hall.stage" }), b: put("guard", { at: "hall", patrol: ["hall.middle", "yard", "hall.stage"] }), c: put("crate", { at: [2, 0, 10], facing: 30 }), rug: put("rug", { at: "hall.middle" }), g: put("guest", { in: "yard" }) })))
  const a = edges(m, "a")
  holds(Math.hypot(a.u + 3, a.v + 2) < 1.2, "by the stage, off the way of the guard")
  near(m.at("c").block.at[0], 2, "a point"); near(m.at("c").heading * 180 / Math.PI, 30, "a number for facing", 0.1)
})
test("spots that something stands on", () => {
  const m = sound(make(inHall({ a: put("crate", { at: "hall.stage" }), b: put("guard", { at: "hall.stage" }) })))
  near(edges(m, "a").u, -3, "the crate is right on it"); holds(Math.hypot(edges(m, "b").u + 3, edges(m, "b").v + 2) < 1.5, "the guard stands beside it")
  holds(Math.hypot(m.filled.spots["hall.stage"]![0] - m.level.spots["hall.stage"]![0], m.filled.spots["hall.stage"]![2] - m.level.spots["hall.stage"]![2]) > 0.2, "the spot moves beside what stands on it")
})
test("fills a doorway", () => {
  const place: PlaceFacts = { base: "hall", areas: { office: room("4x3 m", { north_of: "hall", door_to: "hall" }) }, things: { door: put("door", { fills: "office.door" }), safe: put("safe", { in: "office", against: "north" }) }, start: "yard.middle" }, m = sound(make(place))
  const d = m.level.doors.find(d => d.spots.includes("office.door"))!, p = m.at("door")
  near(p.block.at[0], d.at[0], "x"); near(p.block.at[2], d.at[2], "z"); near(Math.abs(Math.sin(p.heading - d.heading)), 0, "it lies in the wall")
  refuses({ ...place, things: { door: put("gate", { fills: "office.door" }) } }, "things.door", "1.6 m wide", "0.9 m", "door_to: { to: \"hall\", wide: 1.6, high: 2.05 } in office")
  sound(make({ ...place, areas: { office: room("4x3 m", { north_of: "hall", door_to: { to: "hall", wide: 1.6, high: 2.05 } }) }, things: { door: put("gate", { fills: "office.door" }) } }))
  refuses({ ...place, things: { door: put("door", { fills: "office.middle" }) } }, "things.door", "no doorway", "office.door")
  refuses({ ...place, things: { ...place.things, second: put("door", { fills: "office.door" }) } }, "things.second", "door is in that doorway")
})
test("facing", () => both({
  a: put("crate", { in: "hall", against: "north", facing: "east", shift: -3 }), b: put("crate", { in: "hall", against: "north", facing: "wall", shift: 3 }), c: put("guard", { at: "hall.south", facing: "a" }), d: put("guest", { at: "hall.north", facing: "middle" }), e: put("guest", { at: "hall.west", facing: "c" }),
}, m => {
  holds(edges(m, "a").heading === 90 && edges(m, "b").heading === 0, `a direction and the wall: ${edges(m, "a").heading} ${edges(m, "b").heading}`)
  for (const [n, to] of [["c", "a"], ["e", "c"]] as const) { const p = m.at(n), q = m.at(to); near(wrap(Math.atan2(q.block.at[0] - p.at[0], p.at[2] - q.block.at[2]) - p.heading), 0, `${n} looks at ${to}`, 0.02) }
}))
test("facing out of a corner", () => both({ a: put("crate", { in: "hall", corner: "south_west", facing: "middle" }), b: put("crate", { in: "hall", corner: "north_east", facing: "a" }) }, m => {
  const mid = m.level.areas["hall"]!.axes, a = m.at("a"), b = m.at("b")
  near(wrap(Math.atan2(mid.x - a.block.at[0], a.block.at[2] - mid.z) - a.heading), 0, "one looks at the middle", 0.05)
  near(wrap(Math.atan2(a.block.at[0] - b.block.at[0], b.block.at[2] - a.block.at[2]) - b.heading), 0, "and the other at that one", 0.05)
}))
test("sizes of models come from the engine", () => { const m = sound(make(inHall({ it: put("model", { in: "hall" }) }))); near(m.at("it").block.half[1] * 2, 1.7, "its height") })

// --- What does not fit

test("a wall without room", () => {
  refuses(inRoom({ it: put("wide", { in: "hall", against: "north" }), shelf: put("shelf", { in: "hall", against: "north", shift: 0 }) }, "4x3.5 m"), "things.it", "it does not fit against the north wall of hall", "it is 2.6 m wide", "the longest free stretch is 1.5 m", "between", "shelf", "against: \"")
  refuses(inHall({ it: put("crate", { in: "yard", against: "north" }) }), "things.it", "no wall")
  refuses(inHall({ it: put("tower", { in: "hall", against: "west" }) }), "things.it", "3.4 m high", "3 m")
})
test("a surface without room", () => {
  refuses(inHall({ lamp: put("lamp", { in: "hall" }), it: put("crate", { on: "lamp" }) }), "things.it", "0.5 m x 0.5 m", "lamp only 0.2 m x 0.2 m")
  refuses(inHall({ desk: put("desk", { in: "hall" }), it: put("lamp", { on: "desk", shift: 2 }) }), "things.it", "shift of 2 m")
  refuses(inHall({ safe: put("open_safe", { in: "hall" }), it: put("crate", { on: "safe" }) }), "things.it", "0.5 m high", "0.4 m inside safe")
})
test("a door without room to swing", () => refuses(inRoom({ safe: put("open_safe", { in: "hall", corner: "north_west" }), it: put("safe_door", { next_to: "safe", side: "front", gap: 0 }) }), "things.it", "it would swing into the west wall"))
test("ways stay open", () => {
  const office = { office: room("4x3 m", { north_of: "hall", door_to: "hall" }) }, at = (point: V3, kind = "shelf"): PlaceFacts => ({ base: "hall", areas: office, things: { it: put(kind, { at: point }) }, start: "yard.middle" })
  const door = base(at([0, 0, 0]), scenes).doors.find(d => d.spots.includes("office.door"))!.at
  const m = make(at([door[0], 0, door[2]]))
  holds(m.refused.length > 0, "nothing stands in a doorway")
  const start = make({ base: "hall", things: { it: put("crate", { at: "yard.middle" }) }, start: "yard.middle" })
  holds(start.refused.length === 0 && Math.hypot(start.at("it").block.at[0], start.at("it").block.at[2] - 11) > 0.5, "nothing stands at the start")
  // A corridor that a crate would close.
  const hallway: PlaceFacts = { areas: { a: room("3x3 m", { door_to: "b" }), b: room("1.3x6 m", { north_of: "a" }), c: room("3x3 m", { north_of: "b", door_to: "b" }) }, things: { it: put("desk", { in: "b" }) }, start: "a" }
  refuses(hallway, "things.it", "it finds no place in b", "1.3 m x 6 m")
})
test("wrong names and relations that don't go together", () => {
  refuses(inHall({ it: put("crate", { in: "hal" }) }), "things.it", "hall")
  refuses(inHall({ it: put("crat", { in: "hall" }) }), "things.it", "crate")
  refuses(inHall({ it: put("crate", { on: "tabel" }) }), "things.it", "hall.counter")
  refuses(inHall({ it: put("crate", { in: "hall", against: "up" }) }), "things.it", "north")
  refuses(inHall({ it: put("crate", { at: "hall.stage", against: "north" }) }), "things.it", "can't be told too")
  refuses(inHall({ it: put("crate", {}) }), "things.it", "where it is")
  refuses(inHall({ it: put("guard", { in: "hall", patrol: ["hall.stag"] }) }), "things.it", "hall.stage")
  refuses(inHall({ it: put("crate", { in: "yard", at: "hall.stage" }) }), "things.it", "not in yard")
  const m = make(inHall({ a: put("lamp", { on: "b" }), b: put("desk", { next_to: "c" }), c: put("crate", { next_to: "a" }), d: put("crate", { in: "hall" }) }))
  holds(m.refused.length === 1 && m.refused[0]!.why.includes("none of them has a place"), `a circle: ${m.refused.map(r => r.why).join("; ")}`)
  holds(m.filled.things["d"] !== undefined, "the others have their places")
  const many = make(inHall({ a: put("crate", { in: "hal" }), b: put("lamp", { on: "nothing" }), c: put("tower", { in: "hall" }) }))
  holds(many.refused.length === 3, "all is told at once")
})

// --- Order and small changes

const FURNISHED: Record<string, PutFacts> = {
  safe: put("safe", { in: "hall", against: "north" }), desk: put("desk", { in: "hall", against: "west" }), chair: put("chair", { next_to: "desk", side: "front" }), lamp: put("lamp", { on: "desk" }), key: put("key", { on: "desk" }), book: put("book", { on: "safe" }),
  shelf: put("shelf", { in: "hall" }), crate: put("crate", { in: "hall" }), second: put("crate", { in: "hall" }), painting: put("painting", { in: "hall", against: "east", height: 1.5 }), rug: put("rug", { at: "hall.middle" }), guard: put("guard", { at: "hall.south" }),
}
const spots = (m: Made): Record<string, string> => Object.fromEntries(Object.values(m.filled.things).map(p => [p.name, [...p.at, p.heading].map(n => n.toFixed(3)).join(" ")]))
test("the order in the file does not matter", () => {
  const first = spots(sound(make(inHall(FURNISHED)))), sorted = (f: (a: string, b: string) => number): string => { const s = spots(make(inHall(Object.fromEntries(Object.keys(FURNISHED).sort(f).map(n => [n, FURNISHED[n]!]))))); return Object.keys(first).filter(n => s[n] !== first[n]).join(" ") }
  for (const f of [(a: string, b: string) => a < b ? -1 : 1, (a: string, b: string) => a < b ? 1 : -1, (a: string, b: string) => a.length - b.length]) { const moved = sorted(f); holds(moved === "", `moved: ${moved}`) }
})
test("a small change moves little else", () => {
  const first = spots(make(inHall(FURNISHED))), then = spots(sound(make(inHall({ ...FURNISHED, extra: put("crate", { in: "hall" }) })))), moved = Object.keys(first).filter(n => then[n] !== first[n])
  holds(moved.length <= 1, `one more crate moved ${moved.join(" ")}`)
  const { lamp: _, ...rest } = FURNISHED, less = spots(make(inHall(rest))), gone = Object.keys(less).filter(n => less[n] !== first[n])
  holds(gone.length <= 1, `without the lamp ${gone.join(" ")} moved`)
})

// --- Questions

test("questions", () => {
  const m = sound(make({ base: "hall", areas: { office: room("4x3 m", { north_of: "hall", door_to: "hall" }) }, things: { ...FURNISHED, box: put("crate", { in: "office" }) }, start: "yard.middle" })), all = Object.values(m.filled.things), order = all.map(p => p.name)
  const after = engine(m.level.base, WALLS, all.map(p => p.person || p.body === "thin" ? null : p.block)), q = questions(m.level, { things: () => m.filled.things, spots: () => m.filled.spots, kinds: () => KINDS, number: n => order.indexOf(n), eyes: () => 1.6 }, after)
  holds(q.areaOf("box") === "office" && q.areaOf("yard") === "yard" && q.isIn("lamp", "hall") && !q.isIn("box", "hall"), "areas of things")
  holds(q.canReach("yard", "safe") && q.canReach("yard", "key"), "the safe and the key can be reached")
  near(q.secondsToWalk("yard.middle", [0, 0, 9]) ?? 0, 2 / 1.6, "seconds")
  holds(q.secondsToWalk("yard", [0, 0, -30]) === null, "nobody walks out of the world")
  holds(q.canSee("hall.middle", "guard") && !q.canSee("yard.west", "safe") && !q.canSee("hall.south", "box"), "walls are in the way of eyes")
  const fits = q.fits("crate", { in: "office" }), big = q.fits([9, 1, 1], { in: "office" }), on = q.fits("lamp", { on: "desk" })
  holds(!(fits instanceof Refusal) && fits.area === "office" && !after.overlaps({ ...fits.block, half: [0.24, 0.2, 0.24] }).length, "one more crate fits")
  holds(big instanceof Refusal, "something of 9 m does not"); holds(!(on instanceof Refusal) && on.on === "desk", "one more lamp stands beside the others")
  try { q.at("sofa"); say("a sofa is not refused") } catch (e) { holds(e instanceof Refusal && (e.more.valid ?? []).length > 0, "what there is instead of a sofa") }
})
test("what hangs over deep furniture is used from its own room", () => {
  const over = { against: "south", shift: 2 }
  const m = sound(make({ base: "hall", areas: { office: room("7x3 m", { north_of: "hall", door_to: "hall" }) }, things: { bed: put("bed", { in: "office", ...over }), picture: put("painting", { in: "office", ...over, height: 1.6 }) }, start: "yard.middle" }))
  const all = Object.values(m.filled.things), order = all.map(p => p.name), after = engine(m.level.base, WALLS, all.map(p => p.block))
  const before = questions(m.level, { things: () => m.filled.things, spots: () => m.filled.spots, kinds: () => KINDS, number: n => order.indexOf(n), eyes: () => 1.6 }, after).before("picture")
  holds(before !== null && areaOf(m.level, before) === "office", `the picture is used from ${before && areaOf(m.level, before)}`)
})
test("what lies on a counter is used from the side where someone is", () => {
  const m = sound(make(inHall({ island: put("wide", { at: "hall.middle" }), key: put("key", { on: "island" }) })))
  const all = Object.values(m.filled.things), order = all.map(p => p.name), after = engine(m.level.base, WALLS, all.map(p => p.block))
  const q = questions(m.level, { things: () => m.filled.things, spots: () => m.filled.spots, kinds: () => KINDS, number: n => order.indexOf(n), eyes: () => 1.6 }, after), key = m.filled.things["key"]!.at
  for (const side of [-1, 1]) {
    const [x, z] = outward(axes(key[0], key[2], m.filled.things["island"]!.heading), 0, side * 2), from: V3 = [x, 0, z], at = q.before("key", from)!
    holds((at[0] - key[0]) * (from[0] - key[0]) + (at[2] - key[2]) * (from[2] - key[2]) > 0, `from the side ${side}`)
  }
})
test("put while a place runs", () => {
  const kind = (more: object): KindDef => ({ model: { box: [0.5, 0.5, 0.5] }, ...more }) as unknown as KindDef
  const place = { areas: { hall: room("6x5 m") }, things: { box: put("box", { in: "hall", against: "north" }), other: put("box", { in: "hal" }) }, start: "hall.south" } as unknown as PlaceDef
  const files = { game: {}, kinds: new Map([["box", kind({})]]), characters: new Map(), places: new Map([["home", place]]), models: new Map(), clips_there: new Map(), origins: new Map(), bases: new Map(), materials: new Map() } as unknown as Files
  const laid = levelOf(files, "home"), h = engine(laid.base, [], []), problems: Refusal[] = []
  // Each line comes from the same line of the TypeScript.
  Object.assign(host, h, { wet: () => false, file: (name: string) => name === "places/home.js.map" ? `{"mappings":"AAAA${";AACA".repeat(9)}","sources":["../../places/home.ts"]}` : name === "places/home.js" ? "import { place, put } from \"ichor\";\n// things: { other: 1 }\nexport default place({\n  areas: {},\n  things: {\n    box: put(\"box\", { other: 2 }),\n    \"other\": put(\"box\", { in: \"hal\" }),\n  },\n});\n" : "" })
  const placed = laid.fill({}, problems)
  holds(problems.length === 1 && problems[0]!.more.at === "places/home.ts:7", `the line of a mistake: ${problems.map(p => `${p.more.at} ${p.why}`).join("; ")}`)
  const b = placed.get("box")!, after = engine(laid.base, [], [b.block])
  Object.assign(host, after, { where: () => ({ at: b.at, turn: b.turn, speed: [0, 0, 0] }) })
  const p = laid.map.resolve("player", "player", { at: "hall.middle" })
  near(p.at[0], laid.map.at("hall.middle")![0], "the player at a spot", 0.3); holds(laid.map.isIn(p.at, "hall"), "in the hall")
  const moved = laid.map.resolve("box", "box", { in: "hall", against: "south" })
  holds(moved.at[2] > 2, "a thing at another wall")
  try { laid.map.resolve("box", "box", { on: "table" }); say("a table is not refused") } catch (e) { holds(e instanceof Refusal && e.more.at === undefined, "a refusal without a place, so that the trace tells it") }
  const known = knownPlaces(files)
  holds(known.areas["hall"]!.includes("door") === false && known.bases.includes("honore"), "names of all places")
})

// --- The plan

function plans(m: Made, name: string, wide: number, high: number): void {
  const p = plan(m.place, m.level, m.filled, { name, wide, high, goal: "hall" }), texts = p.shapes.flatMap(s => "text" in s ? [s] : [])
  holds(p.text.split("\n").length <= 60, `${name}: ${p.text.split("\n").length} lines`)
  for (const [i, a] of texts.entries()) {
    holds(a.at[0] >= 0 && a.at[1] >= 0 && a.at[0] + a.wide <= wide + 1 && a.at[1] + a.size <= high, `${name}: ${a.text} is in the picture`)
    for (const b of texts.slice(i + 1)) if (a.at[0] < b.at[0] + b.wide && a.at[0] + a.wide > b.at[0] && a.at[1] < b.at[1] + b.size && a.at[1] + a.size > b.at[1]) say(`${name}: ${a.text} lies on ${b.text}`)
  }
  for (const n in m.filled.things) holds(p.text.includes(n), `${name}: ${n} is in the text`)
  holds(texts.some(t => t.text === "north") && texts.some(t => t.text.endsWith(" m")) && texts.some(t => t.text === "start"), `${name}: north, a scale and the start`)
}
test("a plan", () => { const m = make(inHall({ ...FURNISHED, walker: put("guest", { at: "yard", patrol: ["yard", "hall.stage", "hall.entrance"] }) })); plans(m, "small", 640, 480); plans(m, "large", 1400, 1100) })

// --- The real scenes

test("the scenes of the engine", () => {
  for (const [name, s] of Object.entries(real)) {
    const l = base({ base: name, things: {}, start: s.start.at }, real)
    for (const r of l.refused) say(`${name}: ${r.why}`)
    const doors = l.doors.flatMap(d => d.spots)
    for (const n in l.spots) { if (doors.includes(n)) continue; const a = l.areas[n.split(".")[0]!]; if (!a || !meet({ x: l.spots[n]![0], z: l.spots[n]![2], hu: 0.01, hv: 0.01, turn: 0 }, slabOf(a), -0.35)) say(`${name}: ${n} is not in its area`) }
    for (const n in l.surfaces) holds(l.areas[l.surfaces[n]!.area] !== undefined, `${name}: ${n} is in an area`)
  }
})

// --- Open ground

/** Ground that rises to the east by a tenth, with a round lake of 20 m whose water is at -1. */
const slope: AskLand & { told: LandMade | null } = {
  told: null,
  begin(land) { this.told = land },
  at(x, z) { const shore = Math.hypot(x - 20, z) - 10; return { y: shore < 0 ? -3 : x / 10, water: shore < 30 ? -1 : null, shore, whose: shore < 30 ? 0 : null } },
}
const LAND: LandFacts = {
  size: 120,
  features: { lake: { is: "lake", at: [20, 0], wide: 20 }, yard: { is: "level", at: [-20, 10], wide: 12 }, trail: { is: "path", along: [[-50, -40], [-20, -30], [-10, 0]] } },
  plants: { grass: { grow: "grass" }, wood: { grow: "pine", in: "yard", away_from: { lake: 3 } } },
}
const onLand = (more: Partial<PlaceFacts>): Layout => base({ land: LAND, things: {}, start: "trail.start", ...more }, scenes, [], slope)
test("a land has an area for each feature", () => {
  const l = onLand({ areas: { cabin: room("5x4 m", { door_to: "yard" }), field: zone([-40, 20], [-30, 30]) } })
  for (const r of l.refused) say(r.why)
  near(l.spots["trail.start"]![1], -5, "the height of a spot")
  near(l.spots["field"]![1], -3.5, "the height of a zone")
  near(l.areas["cabin"]!.floor, -2, "the floor of a room on level ground")
  const [x, , z] = l.spots["lake.west"]!
  holds(slope.at(x, z).shore > 0.5 && slope.at(x, z).shore < 1.5 && z === 0 && x < 20, "the spot of a lake is on dry ground at its shore")
  holds(isIn(l, [20, -2, 0], "lake") && !isIn(l, [20, 0, 0], "lake") && !isIn(l, [35, -2, 0], "lake"), "in the lake is who is in its water")
  holds(l.areas["lake"]!.water?.height === -1, "a lake tells the height of its water")
  holds(isIn(l, [-20, -3, -30], "trail") && !isIn(l, [-20, -3, -20], "trail"), "a path is as wide as it is")
  holds(isIn(l, [55, 5.5, 50], "ground") && areaOf(l, [-20, -2, -30]) === "trail", "all of it is ground")
  const made = l.base.land!
  holds(made.shapes.map(s => s.is).join() === "lake,level,level" && made.plants.length === 2 && l.base.clear.length === 15, "what the engine gets")
  holds(names({ land: LAND }, scenes).areas["trail"]!.includes("end"), "names of spots")
})
test("nothing grows in the rooms of a place without a land", () => {
  const l = base({ areas: { hall: room("6x5 m", {}) }, things: {}, start: "hall.middle" }, scenes, [], slope)
  const [x, z, wide, deep] = l.base.clear
  holds(l.base.clear.length === 10 && x === l.areas["hall"]!.axes.x && z === l.areas["hall"]!.axes.z && wide! > 3 && deep! > 2.5, "the room keeps plants out")
})
test("what a land refuses", () => {
  const why = (land: Partial<LandFacts>): string => base({ land: { ...LAND, ...land }, things: {}, start: "ground.middle" }, scenes, [], slope).refused.map(r => `${r.why} ${JSON.stringify(r.more)}`).join("; ")
  holds(why({ features: { a: { is: "hil", at: [0, 0] } }, plants: {} }).includes("hill"), "an unknown feature")
  holds(why({ features: { a: { is: "path" } }, plants: {} }).includes("two points"), "a path without points")
  holds(why({ features: { a: { is: "sea" } }, plants: {} }).includes("north"), "a sea without a side")
  holds(why({ features: { a: { is: "hill", at: [90, 0] } }, plants: {} }).includes("outside"), "a hill outside")
  holds(why({ plants: { a: { grow: "palm" } } }).includes("birch"), "an unknown plant")
  const fence = (of: string): string => why({ features: { a: { is: "fence", along: [[5, 5], [9, 9]], of } }, plants: {} })
  holds(fence("blorp").includes("no material") && fence("blorp").includes("blorp"), "a fence of an unknown material")
  holds(fence("blorp").includes("oak") && fence("oak") === "" && fence("#888888") === "", "a fence of oak or of a color")
  holds(why({ plants: { a: { grow: "oak", in: "wood" } } }).includes("lake"), "a plant in something unknown")
  holds(why({ plants: { a: { grow: "oak", every: 0.1 } } }).includes("1.5"), "oaks that stand too close")
  holds(why({ size: 5 }).includes("20 to 1000"), "a land that is too small")
  holds(why({ height: x => 1 / (x - x) }).includes("no height"), "a height that is no number")
  const no = base({ land: { size: 60, rough: 2 }, areas: { cabin: room("4x4 m") }, things: {}, start: "ground" }, scenes, [], slope).refused
  holds(no.some(r => r.why.includes("level")), "a room without level ground")
})

// --- Sixty things in one room

const CROWDED: Record<string, PutFacts> = {}
for (let i = 0; i < 4; i++) {
  CROWDED[`desk_${i}`] = put("desk", { in: "hall" }); CROWDED[`chair_${i}`] = put("chair", { next_to: `desk_${i}`, side: "front" }); CROWDED[`lamp_${i}`] = put("lamp", { on: `desk_${i}` })
  CROWDED[`shelf_${i}`] = put("shelf", { in: "hall" }); CROWDED[`safe_${i}`] = put("safe", { in: "hall", against: ["north", "east", "south", "west"][i]! }); CROWDED[`book_${i}`] = put("book", { on: `desk_${i}` })
  CROWDED[`painting_${i}`] = put("painting", { in: "hall", against: ["north", "east", "south", "west"][i]!, height: 2 }); CROWDED[`guest_${i}`] = put("guest", { in: "hall" }); CROWDED[`key_${i}`] = put("key", { on: `safe_${i}` })
}
for (let i = 0; i < 24; i++) CROWDED[`crate_${i}`] = put(i % 3 ? "crate" : "chair", { in: "hall" })
let level: Layout, crowded: Boxes, asked: (() => void)[] = []
const PLACES: Record<"room" | "hall", PlaceFacts> = { room: { areas: { hall: room("14x11 m") }, things: CROWDED, start: "hall.middle" }, hall: inHall(CROWDED) }
test("sixty things in one room", () => { const m = sound(make(PLACES.room)); holds(Object.keys(m.filled.things).length === 60, "all have a place"); plans(m, "crowded", 1000, 800) })

// --- Buildings

/** The hall and its yard, with a square beside them where things stand. */
scenes["town"] = {
  ...scenes["hall"]!, areas: { ...scenes["hall"]!.areas, plaza: { from: [10, 0], to: [40, 30], floor: 0 } }, solid: { "the kiosk": { thing: "plaza.kiosk", from: [28.5, 10.5], to: [31.5, 13.5] } },
  treeShape: { trunk: 0.35, crown: { from: 2.4, radius: 2.5 } },
  things: [
    ["lamp_post", "lanterns", 15, 10, 0.4, 0.4, 0, 4, 0], ["lamp_post", "lanterns", 24, 22, 0.4, 0.4, 0, 4, 0], ["tree", "plane", 20, 25, 6, 6, 0, 7, 0], ["kiosk", "kiosk", 30, 12, 3, 3, 0, 3, 0],
    ["table", "table", 1, 9, 0.7, 0.7, 0, 0.7, 30, ["candle", 1, 9, 0.1, 0.1, 0.7, 0.8, 0]],
  ],
}
/** A place on the plaza of the scene, which is open to the sky. */
const onPlaza = (areas: Record<string, AreaFacts>, things: Record<string, PutFacts> = {}, more: Partial<PlaceFacts> = {}): PlaceFacts => ({ base: "town", areas, things, start: { at: [12, 0, 28] }, ...more })
const shop = (how: object = {}): AreaFacts => room("8x6 m", { at: [20, 12], door_to: "plaza", ...how })
const materialAt = (m: Made, x: number, y: number, z: number): string | null => { const b = [...m.level.base.boxes].reverse().find(b => { const [u, v] = inward(axes(b.block.at[0], b.block.at[2], b.block.turn), x, z); return Math.abs(u) <= b.block.half[0] && Math.abs(v) <= b.block.half[2] && Math.abs(y - b.block.at[1]) <= b.block.half[1] }); return b?.material ?? null }

test("a room at a point of a square, turned", () => {
  const m = sound(make(onPlaza({ shop: shop({ turn: 30 }) }, { desk: put("desk", { in: "shop", against: "north" }), guard: put("guard", { at: "shop.south" }), crate: put("crate", { at: [24, 0, 20] }) })))
  const a = m.level.areas["shop"]!
  near(a.axes.x, 20, "x"); near(a.axes.z, 12, "z"); near(a.axes.turn * 180 / Math.PI, 30, "its turn")
  holds(m.level.doors.some(d => d.of === "shop" && d.to === "plaza"), "it has a doorway to the square")
  holds(areaOf(m.level, [20, 0.1, 12]) === "shop" && !isIn(m.level, [20, 0.1, 12], "plaza") && isIn(m.level, [12, 0.1, 28], "plaza"), "who is in the shop is not on the square")
  // The spot in the middle of the square would be in the shop or in its wall.
  const p = m.level.spots["plaza.middle"]!
  holds(isIn(m.level, p, "plaza"), "the middle of the square is on the square")
})
test("the doorway of a room by itself looks to the middle of what it leads to", () => {
  for (const [at, side, heading] of [[[15, 15], "east", 90], [[35, 16], "west", -90], [[25, 24], "north", 0], [[25, 5], "south", 180]] as const) {
    const m = make(onPlaza({ shop: room("4x4 m", { at, door_to: "plaza" }) }, {}, { start: "plaza.south", without: ["plaza.lamp_posts", "plaza.trees"] }))
    near(Math.abs(wrap(m.level.doors.find(d => d.of === "shop")!.heading - heading * Math.PI / 180)), 0, `the way out to the ${side}`)
  }
})
test("rooms beside a room on a square make a house", () => {
  const m = sound(make(onPlaza({ shop: shop({ turn: 15, outside: "brick" }), store: room("4x6 m", { west_of: "shop", door_to: { to: "shop", wide: 2, high: 2.4 }, outside: "brick" }) }, { shelf: put("shelf", { in: "store", against: "west" }), guest: put("guest", { in: "shop" }) })))
  const d = m.level.doors.find(d => d.of === "store")!
  near(d.wide, 2, "the width of the opening"); near(d.high, 2.4, "its height"); near(m.level.areas["store"]!.axes.turn, m.level.areas["shop"]!.axes.turn, "the turn of both", 1e-6)
})
test("a door too large for its doorway is told how large to make it", () => {
  const big = put("house", { fills: "shop.door" })
  const m = make(onPlaza({ shop: shop() }, { big }))
  const r = m.refused
  holds(r.some(r => r.why.includes("does not fit into the doorway shop.door: it is") && r.more.valid?.some(v => v.startsWith("door_to: { to: \"plaza\", wide: ") && v.endsWith(" in shop"))), JSON.stringify(r))
})
test("a room on a square takes away what stands in it", () => {
  const m = make(onPlaza({ shop: room("8x6 m", { at: [16, 11], door_to: { to: "plaza", side: "south" } }) }, {}, { start: { at: [30, 0, 25] } }))
  holds(m.refused.length === 0, m.refused.map(r => r.why).join("; "))
  holds(m.level.gone.map(g => g.name).join() === "plaza.lamp_post_1", `gone are ${m.level.gone.map(g => g.name).join()}`)
  holds(m.level.standing.length === 4 && m.level.base.gone.length === 1 && m.level.base.gone[0]!.of === "lanterns", "the others stand")
})
test("things of the scene go by their names", () => {
  const all = make(onPlaza({})), named = removable(all.level.standing)
  for (const n of ["plaza.lamp_posts", "plaza.lamp_post_1", "plaza.lamp_post_2", "plaza.tree", "plaza.trees", "plaza.kiosk", "yard.table"]) holds(named.includes(n), `${n} is no name, but ${named.join()}`)
  const m = make(onPlaza({ shop: room("6x5 m", { at: [30, 12], door_to: "plaza" }) }, {}, { without: ["plaza.kiosk", "yard.tables"] }))
  holds(m.refused.length === 0, m.refused.map(r => r.why).join("; "))
  holds(m.level.base.gone.map(g => g.of).join() === "table,candle,kiosk" || m.level.base.gone.map(g => g.of).join() === "kiosk,table,candle", `gone are ${m.level.base.gone.map(g => g.of).join()}`)
  refuses(onPlaza({}, {}, { without: ["plaza.lamp"] }), "without", "plaza.lamp_posts")
  refuses(onPlaza({ shop: room("6x5 m", { at: [30, 12], door_to: "plaza" }) }), "areas.shop", "the kiosk", 'without: ["plaza.kiosk"]', "at: [")
})
test("a thing of the scene belongs to the area that it stands in, and has a name when it stands in none", () => {
  const town = scenes["town"]!, corner = { from: [12, 8] as const, to: [18, 12] as const, floor: 0 }
  const with_corner = (more: object): void => { scenes["corner"] = { ...town, areas: { ...town.areas, corner: { ...corner, ...more } }, things: [...town.things!, ["bench", "bench", 25, -0.3, 1.5, 0.5, 0, 0.8, 0]] } }
  const names = (): string[] => removable(make(onPlaza({}, {}, { base: "corner" })).level.standing).filter(n => /lamp_post$|bench$/.test(n))
  with_corner({})
  holds(names().sort().join() === "corner.lamp_post,elsewhere.bench,plaza.lamp_post", `an area of its own: ${names().join()}`)
  const m = make(onPlaza({}, {}, { base: "corner", without: ["elsewhere.bench"] }))
  holds(m.refused.length === 0 && m.level.base.gone.map(g => g.of).join() === "bench", `gone are ${m.level.base.gone.map(g => g.of).join()}; ${m.refused.map(r => r.why).join("; ")}`)
  const drawn = make(onPlaza({}, {}, { base: "corner", start: { at: [25, 0, 1] } })), { text } = plan(drawn.place, drawn.level, drawn.filled, { name: "corner", wide: 600, high: 500 })
  holds(text.includes("of the scene elsewhere: bench (25, -0.3)"), `the plan tells ${text}`)
  // What is said to be a part of the plaza has no things of its own.
  with_corner({ part_of: "plaza" })
  holds(!names().includes("corner.lamp_post") && removable(make(onPlaza({}, {}, { base: "corner" })).level.standing).includes("plaza.lamp_post_2"), `a part of the plaza: ${names().join()}`)
  delete scenes["corner"]
})
test("rooms that can't stand at a point", () => {
  refuses(onPlaza({ shop: shop({ at: [-20, 40] }) }), "areas.shop", "open to the sky", "plaza")
  refuses(onPlaza({ shop: shop({ at: [11, 24] }) }), "areas.shop", "outside of plaza", "at: [")
  refuses(onPlaza({ shop: shop({ at: [0, 6] }) }), "areas.shop", "hall")
  refuses(onPlaza({ shop: room("4x4 m", { west_of: "plaza", turn: 5 }) }), "areas.shop", "only a room with at")
  refuses(onPlaza({ shop: shop({ west_of: "plaza" }) }), "areas.shop", "at already says")
})
test("windows with a size, and the doorway beside them", () => {
  const m = make(onPlaza({ shop: shop({ door_to: { to: "plaza", side: "south" }, windows: [{ side: "south", wide: 4, high: 2.2, low: 0.4 }, { side: "north", wide: 1, shift: -2 }] }) }))
  holds(m.refused.length === 0, m.refused.map(r => r.why).join("; "))
  const w = m.level.windows.find(w => w.side === "south")!, d = m.level.doors.find(d => d.of === "shop")!, a = m.level.areas["shop"]!, [u] = inward(a.axes, d.at[0], d.at[2])
  near(w.wide, 4, "its width"); near(w.low, 0.4, "its lower edge"); near(w.high, 2.2, "its height"); near(m.level.windows.find(w => w.side === "north")!.at, -2, "the shift of the other")
  holds(Math.abs(u - w.at) >= w.wide / 2 + d.wide / 2 + 0.1, `the doorway at ${u} is beside the window at ${w.at}`)
  // Glass and three bars between its edges: panes are 1.33 m wide.
  const z = 12 + 3 + 0.06, kinds = Array.from({ length: 400 }, (_, i) => materialAt(m, 20 + w.at - 2 + (i + 0.5) / 100, 1.5, z)), panes = kinds.filter((k, i) => k === "glass" && kinds[i - 1] !== "glass").length
  holds(panes === 3, `it has ${panes} panes`)
  holds(materialAt(m, 20 + w.at, 0.2, z) === "paint", "there is wall below it")
  refuses(onPlaza({ shop: shop({ windows: [{ side: "south", wide: 9 }] }) }), "areas.shop", "9 m wide", "7.7 m")
  refuses(onPlaza({ shop: shop({ windows: [{ side: "south", high: 2.5, low: 0.5 }] }) }), "areas.shop", "2.8 m high")
  refuses(onPlaza({ shop: shop({ door_to: { to: "plaza", side: "south", wide: 3 }, windows: [{ side: "south", wide: 6 }] }) }), "areas.shop", "the window beside it")
  refuses(onPlaza({ shop: shop({ door_to: { to: "plaza", wide: 12 } }) }), "areas.shop", "12 m wide")
  refuses(onPlaza({ shop: shop({ door_to: { to: "plaza", high: 3 } }) }), "areas.shop", "3 m high")
  refuses(onPlaza({ shop: shop(), store: room("4x6 m", { west_of: "shop", door_to: "shop", windows: [{ side: "east", wide: 1 }] }) }), "areas.store", "shop is behind it", "side: \"west\"")
})
test("outer walls and roofs", () => {
  const m = make(onPlaza({ shop: shop({ walls: "#ffffff", outside: "brick", roof: "hip" }), store: room("4x6 m", { west_of: "shop", door_to: "shop", outside: "brick", roof: { is: "gable", of: "#7a3b2a", pitch: 45 } }), shed: room("3x3 m", { at: [35, 25], door_to: "plaza" }) }))
  holds(m.refused.length === 0, m.refused.map(r => r.why).join("; "))
  holds(materialAt(m, 22, 1.5, 12 + 3 + 0.12 + 0.015) === "brick" && materialAt(m, 22, 1.5, 12 + 3 + 0.05) === "paint #ffffff", "the shop is of brick outside and white inside")
  // Where the rooms touch there is no brick in the wall.
  for (const x of [15.99, 15.95, 15.85, 15.8, 15.7]) holds(materialAt(m, x, 2.6, 10) !== "brick", `there is brick between the rooms at ${x}`)
  const [hip, gable] = [m.level.base.roofs.find(r => r.hip), m.level.base.roofs.find(r => !r.hip)]
  holds(m.level.base.roofs.length === 2 && !!hip && !!gable, "two of them have a roof")
  near(hip!.half[0], 4.15, "half of the hip roof along its ridge"); near(hip!.high, 3.15 * Math.tan(35 * Math.PI / 180), "how high it is"); near(hip!.turn, 0, "the ridge of the wide room")
  near(gable!.high, 2.15, "how high the gable is"); near(gable!.turn, Math.PI / 2, "the ridge of the deep room"); holds(gable!.material === "paint #7a3b2a" && gable!.gable === "brick", "its materials")
  refuses(onPlaza({ shop: shop({ roof: "dome" }) }), "areas.shop", "gable")
  refuses(onPlaza({ shop: shop({ roof: { is: "hip", pitch: 80 } }) }), "areas.shop", "80 degrees")
})
test("a room on a land stands where that is level", () => {
  const hill: AskLand = { begin: () => undefined, at: x => ({ y: x > 10 ? (x - 10) * 0.2 : 0, water: null, shore: 1e6, whose: null }) }
  const land = { size: 100, rough: 1 } as LandFacts, at = (x: number): Layout => base({ land, areas: { hut: room("4x4 m", { at: [x, 0], door_to: "ground" }) }, things: {}, start: "ground.south" }, scenes, [], hill)
  holds(at(-10).refused.length === 0, at(-10).refused.map(r => r.why).join("; "))
  holds(at(30).refused.some(r => r.why.includes("goes up by") && r.why.includes('is: "level"')), "a slope is refused")
  // Points count from the ground, and from the floor of a room.
  const l = base({ land, areas: { hut: room("4x4 m", { at: [-10, 0], door_to: "ground" }) }, things: {}, start: { at: [30, 0, 0] } }, scenes, [], hill)
  near(l.start.at[1], 4, "the height of the start"); holds(l.start.area === "ground", `the start is in ${l.start.area}`)
  near(pointIn(l.areas, [20, 1, 5])[1], 3, "a point above the slope"); near(pointIn(l.areas, [-10, 1, 0])[1], l.areas["hut"]!.floor + 1, "a point in the hut")
})
test("the solid parts of a model", () => {
  holds(HOUSE.length === 8, `the house has ${HOUSE.length} parts`)
  const [part] = solidsOf([{ parts: [{ box: [2, 1, 0.2], at: [0, 0, 1] }], turn: [90, 0, 0], at: [0, 1, 0] }], [4, 4, 4])
  // A quarter turn clockwise brings what is at the back to the left as seen from above with the front up.
  near(part!.size[0], 0.2, "its width"); near(part!.size[2], 2, "its depth"); near(part!.middle[0], -1, "x"); near(part!.middle[1], 1.5, "y"); near(part!.middle[2], 0, "z")
})
test("things, people and the start fit into a house that is one model", () => {
  const field = (things: Record<string, PutFacts>, start: PlaceFacts["start"] = { at: [0, 0, 0] }): Made => make({ areas: { site: zone([-6, -6], [6, 6]) }, things: { house: put("house", { at: [0, 0, 0], facing: "north" }), ...things }, start })
  const m = field({ safe: put("safe", { at: [1.5, 0, 1.2], facing: "north" }), rack: put("rack", { at: [-1.5, 0, 1.3], facing: "north" }), book: put("book", { at: [-1.5, 1, 1.3] }), guard: put("guard", { at: [1, 0, -0.6] }) })
  holds(m.refused.length === 0, m.refused.map(r => r.why).join("; "))
  near(m.at("safe").block.at[1] - m.at("safe").block.half[1], 0.04, "the safe stands on the floor of the house"); near(m.at("book").at[1], 1, "the book is on a board of the rack")
  // The walls are still in the way, and so are the boards.
  holds(field({ safe: put("safe", { at: [2.4, 0, 0] }) }).refused.some(r => r.why.includes("house is in the way")), "a safe in the wall is refused")
  holds(field({ rack: put("rack", { at: [-1.5, 0, 1.3], facing: "north" }), book: put("book", { at: [-1.5, 0.92, 1.3] }) }).refused.some(r => r.why.includes("rack is in the way")), "a book in a board is refused")
  holds(field({ crate: put("crate", { at: [0, 0, -1.9] }), safe: put("safe", { at: [1.5, 0, 1.2], facing: "north" }) }).refused.some(r => r.why.includes("close the way")), "a crate in its only doorway is refused")
})
test("walls meet at corners, and a floor lies below things", () => {
  const m = make({ areas: { site: zone([-8, -8], [8, 8]) }, start: { at: [2.2, 0, 1.5] }, things: {
    floor: put("slab", { at: [0, 0, 0], facing: "north" }), north: put("long_wall", { at: [0, 0, -2], facing: "north" }), west: put("long_wall", { at: [-2.4, 0, 0.4], facing: "east" }), desk: put("desk", { at: [0.5, 0, 0], facing: "south" }),
  } })
  holds(m.refused.length === 0, m.refused.map(r => r.why).join("; "))
  holds(make({ areas: { site: zone([-8, -8], [8, 8]) }, start: { at: [0, 0, 6] }, things: { a: put("long_wall", { at: [0, 0, 0], facing: "north" }), b: put("long_wall", { at: [2, 0, 0.1], facing: "north" }) } }).refused.length > 0, "walls along each other can't be in one place")
})
test("what does not show at first is in the way of nothing", () => {
  const place = inRoom({ a: put("crate", { at: [1, 0, 1] }), b: put("crate", { at: [1, 0, 1] }), c: put("safe", { at: [1, 0, 1] }) }), level = base(place, scenes), host = engine(level.base, [])
  const all = fill(place, level, KINDS, host, new Set(["a", "b"]))
  holds(all.refused.length === 0, all.refused.map(r => r.why).join("; "))
  near(all.things["a"]!.at[0], 1, "x of a hidden one"); holds(fill(place, level, KINDS, host, new Set(["a"])).refused.length > 0, "two that show can't be in one place")
})
test("what stands on a counter is used from the side that its front looks to", () => {
  const m = make({ areas: { hall: room("8x7 m") }, start: "hall.south", things: { counter: put("wide", { at: [0, 0, 0], facing: "south" }), plate: put("lamp", { on: "counter", facing: "north" }), cup: put("lamp", { on: "counter", next_to: "plate", facing: "south" }) } })
  holds(m.refused.length === 0, m.refused.map(r => r.why).join("; "))
  const host = engine(m.level.base, [], Object.values(m.filled.things).map(p => p.block)), names = Object.keys(m.filled.things)
  const ask = questions(m.level, { things: () => m.filled.things, spots: () => m.filled.spots, kinds: () => KINDS, number: n => names.indexOf(n), eyes: () => 1.6 }, host)
  const [north, south] = [ask.before("plate", [0, 0, 2.5])!, ask.before("cup", [0, 0, -2.5])!]
  holds(north[2] < -0.5, `the plate is used from ${north.join()}`); holds(south[2] > 0.5, `the cup is used from ${south.join()}`)
})
test("the refusal names what of the scene is in the way", () => {
  const m = make(onPlaza({}, { crate: put("crate", { at: [15, 0, 10] }) }))
  // The stand-in for the engine has no lamp posts, so only the name is looked up here.
  holds(m.level.standing.some(s => s.name === "plaza.lamp_post_1" && s.foot.x === 15), "the lamp post is known with its place")
})
test("the café without its tables, and a shop on the square", () => {
  const cafe = base({ base: "honore", without: ["bar.tables", "bar.chairs"], things: {}, start: "sidewalk" }, real)
  holds(cafe.refused.length === 0, cafe.refused.map(r => r.why).join("; "))
  holds(!cafe.surfaces["bar.tables"] && !!cafe.surfaces["bar.counter"] && !!cafe.surfaces["terrace.tables"], "the tops of the tables are gone with them")
  holds(cafe.gone.length > 30 && cafe.gone.every(g => g.area === "bar"), `${cafe.gone.length} are gone`)
  const l = base({ base: "honore", areas: { shop: room("9x7 m", { at: [-24, 3], turn: 15, door_to: "square" }) }, things: {}, start: "far_sidewalk" }, real)
  holds(l.refused.length === 0, l.refused.map(r => r.why).join("; "))
  holds(l.gone.some(g => g.name.startsWith("square.lamp_post")), "a lamp post stood there")
  // The better place that a refusal offers is one, with a doorway that leads to the ground there.
  const far = base({ base: "honore", areas: { shop: room("8x6 m", { at: [-10, 25], door_to: "square" }) }, things: {}, start: "far_sidewalk" }, real).refused[0]!
  const at = /at: \[(-?[\d.]+), (-?[\d.]+)\], door_to: "(\w+)"/.exec(far.more.example ?? "")!
  const again = base({ base: "honore", areas: { shop: room("8x6 m", { at: [Number(at[1]), Number(at[2])], door_to: at[3]! }) }, things: {}, start: "far_sidewalk" }, real)
  holds(again.refused.length === 0, `the example is refused: ${again.refused.map(r => r.why).join("; ")}`)
})
test("all that the bases list can be taken away", () => {
  for (const scene in real) {
    const l = base({ base: scene, things: {}, start: real[scene]!.start.at }, real), groups = removable(l.standing).filter(n => l.standing.some(s => s.group === n))
    holds(l.standing.length > 100 && new Set(l.standing.map(s => s.name)).size === l.standing.length, `${scene} has ${l.standing.length} things with names`)
    const none = base({ base: scene, without: groups, things: {}, start: real[scene]!.start.at }, real)
    holds(none.refused.length === 0 && none.gone.length === l.standing.length && none.base.gone.length >= none.gone.length, `${none.gone.length} of ${l.standing.length} go in ${scene}`)
  }
})

/** What pkg/script/level_tests.blood calls. */
export const functions = {
  count(): string { return String(tests.length) },
  /** Runs one test and returns what is wrong. */
  test(which: string): string {
    const { name, run } = tests[Number(which)]!
    now = name
    wrong.length = 0
    run()
    return wrong.join("\n")
  },
  /** Gets a place with sixty things ready, and notes its questions. */
  ready(which: string): string {
    const p = PLACES[which as "room"]
    level = base(p, scenes)
    crowded = engine(level.base, p.base ? WALLS : [])
    asked = []
    const noted = <A extends unknown[], R>(ask: (...a: A) => R) => (...a: A): R => { asked.push(() => ask(...a)); return ask(...a) }
    const { size, floor, open, way, overlaps } = crowded
    fill(p, level, KINDS, { size: noted(size), floor: noted(floor), open: noted(open), way: noted(way), overlaps: noted(overlaps), cells: crowded.cells })
    return ""
  },
  sixty(which: string): string { const f = fill(PLACES[which as "room"], level, KINDS, crowded); return `${Object.keys(f.things).length} things, ${f.refused.length} refused, ${asked.length} questions` },
  /** Only the answers to the same questions, which the engine gives in no time and `boxes.ts` does not. */
  answers(): string { for (const a of asked) a(); return "" },
}
Object.assign(globalThis, functions)
