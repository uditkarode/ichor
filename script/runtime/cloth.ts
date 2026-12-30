/**
 * Cloth: how a kind describes it, what holds it, and what the engine hears of both. The graphics card moves it, so where it is comes from
 * the engine, some frames late. Without a picture, as in `ichor try`, it stays as it was put.
 */
import { hasPointer, rayThrough } from "./camera.js"
import type { KindDef } from "./defs.js"
import type { ModelMade } from "./handover.js"
import { host } from "./host.js"
import type { V3 } from "./host.js"
import { Refusal, unknown } from "./refusal.js"
import { add, clamp, distance, scale, sub, unit } from "./vec.js"
import type { PersonState, ThingState, World } from "./world.js"

/** A point of a cloth, from 0 to 1 across it and up along its warp, or an edge or a corner by its name. */
export type ClothPart = string | readonly [across: number, up: number]
export interface ClothDef {
  cloth: readonly [wide: number, long: number]
  fabric: string
  /** Others that its pose can give it. */
  fabrics?: readonly string[]
  color?: string
  hangs?: ClothPart | readonly ClothPart[]
  fastens?: Readonly<Record<string, readonly [ClothPart, ClothPart]>>
  hem?: number
  points_apart?: number
  settled?: number
}
/** From one point of a cloth to another. Both are the same for a single point. */
type Line = [number, number, number, number]

const EDGES: Readonly<Record<string, Line>> = {
  top: [0, 1, 1, 1], bottom: [0, 0, 1, 0], left: [0, 0, 0, 1], right: [1, 0, 1, 1],
  top_left: [0, 1, 0, 1], top_right: [1, 1, 1, 1], bottom_left: [0, 0, 0, 0], bottom_right: [1, 0, 1, 0],
}
/** The parts of a body that can hold a cloth, as pkg/people names them. */
const BONES = ["right_hand", "left_hand", "head", "chest", "hips", "right_foot", "left_foot"]
/** Meters of a side: a cloth that is smaller is no cloth, and one that is larger takes more points than the card moves in time. */
const [LEAST, MOST] = [0.05, 12]
/** The most seconds that a cloth falls before the place shows, and the usual and the widest hem in meters. */
const SETTLED = 10
const [HEM, WIDEST_HEM] = [0.01, 0.1]
/** Meters between the points of a cloth: as many as small folds need, which is the usual, and the most with which it still hangs like cloth. */
const [CLOSE, FAR] = [0.01, 0.03]
/** How thick a cloth is for what has to know its size. */
const THICK = 0.01
/** Newtons that a pinch of two fingers holds. */
const PINCH = 40
/** Meters that a pointer reaches, and the nearest that it can bring what it holds. */
const REACH = 300
const NEAREST = 0.15
/** Meters that one step of the wheel moves what the pointer holds, for each meter that it is away. */
const WHEEL = 0.0012

/** How a cloth looks and what of it is fastened, as its pose told it last. */
export interface ClothState { fabric: string; color: string; closed: Record<string, number>; rests: boolean }
/** What holds a cloth. `by` is a thing, or someone with one of BONES, a point, or a line, and nothing for what stays where it is. */
export interface GripState {
  id: number
  name: string
  /** The cloth that named it, or nothing for one of the world. */
  of: string | null
  cloth: string | null
  part: Line | null
  near: V3 | null
  by: { who: string; bone: string | null } | { at: V3 } | { from: V3; to: V3 } | "pointer" | null
  shift: V3
  strength: number | null
  /** Meters that the wheel moved it toward whoever points. */
  nearer: number
}

/** How a rule describes it. */
export interface GripDef { at?: ClothPart | V3; by?: any; bone?: string; shift?: V3; strength?: number; nearer?: number }

export const isCloth = (m: unknown): m is ClothDef => !!m && typeof m === "object" && "cloth" in m
export const clothOf = (w: World, t: ThingState): ClothDef | null => { const { model } = w.kindOf(t); return isCloth(model) ? model : null }
const isList = (h: ClothDef["hangs"]): h is readonly ClothPart[] => Array.isArray(h) && typeof h[0] !== "number"
/** The parts that a cloth hangs by at first, with the names of their grips. */
const hangsBy = (c: ClothDef): (readonly [string, ClothPart])[] => (c.hangs === undefined ? [] : isList(c.hangs) ? c.hangs : [c.hangs]).map((p, i) => [typeof p === "string" ? p : `point_${i + 1}`, p] as const)
/** Its size for whoever puts it somewhere: upright when it hangs, and lying flat otherwise. */
export const sizeOfCloth = (c: ClothDef): V3 => (c.hangs === undefined ? [c.cloth[0], THICK, c.cloth[1]] : [c.cloth[0], c.cloth[1], THICK])

const EXAMPLE = 'model: { cloth: [1.4, 1.4], fabric: "silk", color: "#8a2f3c" }'
function lineOf(p: ClothPart): Line {
  if (typeof p === "string") { const e = EDGES[p]; if (e) return [...e]; throw unknown("part of a cloth", p, Object.keys(EDGES), { example: 'self.grip("hand", { at: "top_left", by: player })' }) }
  if (p.length !== 2 || p.some(x => typeof x !== "number" || x < 0 || x > 1)) throw new Refusal(`${JSON.stringify(p)} is no point of a cloth: it goes from [0, 0] at its lower left corner to [1, 1]`, { valid: ["[0.5, 0.5]", ...Object.keys(EDGES)] })
  return [p[0], p[1], p[0], p[1]]
}

/** What is wrong with a kind of cloth. */
export function clothMistakes(name: string, def: KindDef): Refusal[] {
  const c = def.model
  if (!isCloth(c)) return []
  const out: Refusal[] = [], at = `kinds/${name}.ts`
  if (c.cloth.length !== 2 || c.cloth.some(x => !(x >= LEAST && x <= MOST))) out.push(new Refusal(`a cloth has two sides of ${LEAST} to ${MOST} meters, and not ${JSON.stringify(c.cloth)}`, { at, example: EXAMPLE }))
  if (c.settled !== undefined && !(c.settled >= 0 && c.settled <= SETTLED)) out.push(new Refusal(`a cloth has been falling for 0 to ${SETTLED} seconds when the place shows, and not for ${c.settled}`, { at, example: 'model: { cloth: [1.4, 1.4], fabric: "silk", settled: 3 }' }))
  if (c.hem !== undefined && !(c.hem >= 0 && c.hem <= WIDEST_HEM)) out.push(new Refusal(`the hem of a cloth is 0 to ${WIDEST_HEM} meters wide, and not ${c.hem}`, { at, example: 'model: { cloth: [1.4, 1.4], fabric: "silk", hem: 0.02 }' }))
  if (c.points_apart !== undefined && !(c.points_apart >= CLOSE && c.points_apart <= FAR)) out.push(new Refusal(`the points of a cloth are ${CLOSE} to ${FAR} meters apart, and not ${c.points_apart}`, { at, example: 'model: { cloth: [1.4, 1.4], fabric: "silk", points_apart: 0.02 }' }))
  const odd = (["weight", "made_of", "hold", "rim", "seat", "handle", "aim", "carry", "worn", "travel", "drives", "climb"] as const).filter(k => def[k] !== undefined)
  if (odd.length) out.push(new Refusal(`a cloth has no ${odd.join(" and no ")}. It weighs what its fabric weighs and sounds like that, and a grip holds it and moves it`, { at, example: 'self.grip("hand", { at: "top_left", by: player })' }))
  if (def.body !== "thin") out.push(new Refusal(`a cloth has no body of the kind "${def.body}": it bends around what is solid by itself`, { at, example: EXAMPLE }))
  const parts = [...hangsBy(c).map(p => p[1]), ...Object.values(c.fastens ?? {}).flat()]
  for (const p of parts) try { lineOf(p) } catch (e) { if (!(e instanceof Refusal)) throw e; out.push(new Refusal(e.why, { ...e.more, at })) }
  return out
}

/** How the engine makes it: `upright` is for one that hangs, and the lines of `fastens` are in the order of their names. */
export const clothMade = (name: string, c: ClothDef): ModelMade => ({
  name, size: sizeOfCloth(c), made_of: "fabric", file: null, turn: 0, parts: null,
  cloth: { fabrics: [...c.fabrics ?? []], size: [...c.cloth], upright: c.hangs !== undefined, fabric: c.fabric, color: c.color ?? "#d8d2c4", settled: c.settled ?? 0, hem: c.hem ?? HEM, points_apart: c.points_apart ?? CLOSE, fastens: Object.values(c.fastens ?? {}).map(([a, b]) => [...lineOf(a), ...lineOf(b)]) },
})
export const freshCloth = (def: KindDef): { cloth?: ClothState } => (isCloth(def.model) ? { cloth: { fabric: def.model.fabric, color: def.model.color ?? "#d8d2c4", closed: {}, rests: false } } : {})

// --- What a pose says of it

/** Shows a cloth in the fabric, the color and with the fastenings that its pose asks for. */
export function showCloth(w: World, t: ThingState, want: { fabric?: string; color?: string; fastened?: Record<string, number | boolean> }, always = false): void {
  const c = clothOf(w, t), was = t.cloth
  if (!c || !was) return
  const names = Object.keys(c.fastens ?? {})
  for (const n of Object.keys(want.fastened ?? {})) if (!names.includes(n)) throw unknown(`fastening of ${t.kind}`, n, names, { example: 'fastens: { zip: ["left", "right"] }' })
  const closed = Object.fromEntries(names.map(n => [n, clamp(Number(want.fastened?.[n] ?? 0), 0, 1)]))
  const now = { fabric: want.fabric ?? c.fabric, color: want.color ?? c.color ?? "#d8d2c4", closed, rests: was.rests }
  if (now.fabric !== c.fabric && !c.fabrics?.includes(now.fabric)) throw new Refusal(`${t.name} can't be of ${now.fabric}, since the file of its kind does not say that it can`, { at: `kinds/${t.kind}.ts`, example: `fabrics: ${JSON.stringify([...c.fabrics ?? [], now.fabric])}` })
  if (!always && now.fabric === was.fabric && now.color === was.color && names.every(n => closed[n] === (was.closed[n] ?? 0))) return
  t.cloth = now
  if (!host.dress(t.slot, now.fabric, now.color, names.map(n => closed[n]!))) throw new Refusal(`${t.name} can't be of ${now.fabric} in ${now.color}`, { example: 'pose: ({ self }) => ({ fabric: "silk", color: "#8a2f3c" })' })
}
/** What of a pose is only for a cloth, and what one can't have. */
export function posed(t: ThingState, want: object): void {
  const mine = ["fabric", "color", "fastened"].filter(k => k in want), others = ["turn", "tilt", "slide", "seconds", "model", "lit", "play"].filter(k => k in want)
  if (t.cloth && others.length) throw new Refusal(`${t.name} is a cloth, whose pose has no ${others.join(" and no ")}: what holds it moves it`, { valid: ["fabric", "color", "fastened", "shown", "effect"], example: 'self.grip("hand", { at: "top_left", by: player })' })
  if (!t.cloth && mine.length) throw new Refusal(`${t.name} is no cloth, so its pose has no ${mine.join(" and no ")}`, { example: EXAMPLE })
}

// --- Grips

const same = (g: GripState, of: string | null, name?: string): boolean => g.of === of && (name === undefined || g.name === name)
const isPoint = (x: unknown): x is V3 => Array.isArray(x) && x.length === 3

/** Who or what holds: a thing, someone, a point, a line, or the pointer. */
function holderIn(w: World, how: GripDef): GripState["by"] {
  const { by } = how
  if (by === undefined || by === null) return null
  if (by === "pointer") return "pointer"
  if (isPoint(by)) return { at: [...by] }
  const x = w.meant(by)
  if (x) {
    const bone = "home" in x ? null : how.bone ?? BONES[0]!
    if ("home" in x && how.bone !== undefined) throw new Refusal(`${x.name} is a thing and has no ${how.bone}`, { example: `{ by: "${x.name}", shift: [0, 0.5, 0] }` })
    if ("home" in x && x.cloth) throw new Refusal(`${x.name} is a cloth, and a cloth can't hold another one`, { example: 'fastens: { seam: ["left", "right"] }' })
    if (bone !== null && !BONES.includes(bone)) throw unknown("part of a body", bone, BONES)
    return { who: x.name, bone }
  }
  if (typeof by === "object" && "from" in by && "to" in by) return { from: [...w.point(by.from)] as V3, to: [...w.point(by.to)] as V3 }
  return { at: [...w.point(by)] as V3 }
}

/** The line that a grip is on, which goes on as far as a pointer reaches. */
function lineOfGrip(w: World, by: GripState["by"]): { from: V3; way: V3 } | null {
  if (by === "pointer") return rayThrough(w, ...(hasPointer(w) && w.s.pointer ? [w.s.pointer.x, w.s.pointer.y] as const : [w.size[0] / 2, w.size[1] / 2] as const))
  return by && "from" in by ? { from: by.from, way: unit(sub(by.to, by.from)) } : null
}

/**
 * Lets something take hold of a cloth, or goes on with a grip that has this name already. `t` is the cloth, or nothing for the one
 * that a line meets first. Returns the cloth.
 */
export function grip(w: World, t: ThingState | null, name: string, how: GripDef): ThingState | null {
  if (t && !t.cloth) throw new Refusal(`${t.name} is no cloth, and only a cloth can be gripped`, { example: EXAMPLE })
  if (t?.gone) return null
  const of = t?.name ?? null, was = w.s.grips.find(g => same(g, of, name)), by = how.by === undefined && was ? was.by : holderIn(w, how)
  if (how.strength !== undefined && !(how.strength > 0)) throw new Refusal(`a grip has a strength above 0 newtons, and not ${how.strength}`, { example: 'self.grip("hand", { at: "top", by: player, strength: 40 })' })
  const shift: V3 = how.shift ? [...how.shift] : was?.shift ?? [0, 0, 0], nearer = (was?.nearer ?? 0) + (how.nearer ?? 0)
  const strength = how.strength ?? was?.strength ?? (by === "pointer" || (by && "bone" in by && by.bone) ? PINCH : null)
  if (was && how.at === undefined) { Object.assign(was, { by, shift, strength, nearer }); return t ?? (was.cloth === null ? null : w.thing(was.cloth)) }
  const line = lineOfGrip(w, by), at = how.at
  if (at === undefined && !line) throw new Refusal(`the grip ${name} does not say at which part of the cloth it is`, { valid: ["at: [0.5, 0.5]", ...Object.keys(EDGES).map(e => `at: "${e}"`)], example: 'self.grip("hand", { at: "top_left", by: player })' })
  const met = at === undefined && line ? clothOn(w, line.from, line.way, REACH) : null
  if (at === undefined && (!met || (t && met.thing !== t))) return null
  const cloth = t ?? met!.thing
  release(w, of, name)
  w.s.grips.push({ id: ++w.s.grips_made, name, of, cloth: cloth.name, part: at === undefined || isPoint(at) ? null : lineOf(at), near: isPoint(at) ? [...at] : null, by, shift, strength, nearer })
  w.tale(`${of ?? "world"}.${name}`, `${name} takes hold of ${cloth.name}`)
  return cloth
}
/** Lets one grip go, or all of a cloth or of the world. */
export function release(w: World, of: string | null, name?: string): void {
  if (w.s.grips.some(g => same(g, of, name))) w.s.grips = w.s.grips.filter(g => !same(g, of, name))
}
/** The names of the grips of a cloth or of the world. */
export const gripsOf = (w: World, of: string | null): string[] => w.s.grips.filter(g => same(g, of)).map(g => g.name)
/** Ends all that holds a cloth, or that something or someone holds. */
export function loosen(w: World, who: string): void { w.s.grips = w.s.grips.filter(g => g.cloth !== who && !(g.by && typeof g.by === "object" && "who" in g.by && g.by.who === who)) }

/** A cloth was put somewhere: it is flat there, and only what it hangs by holds it. */
export function lay(w: World, t: ThingState): void {
  const c = clothOf(w, t)
  if (!c || !t.cloth) return
  loosen(w, t.name)
  t.cloth.rests = false
  for (const [name, at] of hangsBy(c)) grip(w, t, name, { at })
}

/** What was told to the engine last. */
const told = new WeakMap<World, string>()
/** Tells the engine what holds what now. */
export function tellGrips(w: World, always = false): void {
  const place = (x: ThingState | PersonState): number => ("home" in x ? x.slot : x === w.s.player ? 1 : x.slot + 2)
  const all = w.s.grips.flatMap(g => {
    const cloth = g.cloth === null ? null : w.thing(g.cloth), line = lineOfGrip(w, g.by)
    if (!cloth || cloth.gone) return []
    const who = g.by && typeof g.by === "object" && "who" in g.by ? w.meant(g.by.who) : null
    return [{
      id: g.id, cloth: cloth.slot, part: g.part ?? [], near: g.near ?? [], strength: g.strength, nearer: g.nearer,
      ...(line ? { eye: line.from, way: line.way } : {}),
      ...(who && g.by && typeof g.by === "object" && "bone" in g.by ? { [g.by.bone === null ? "thing" : "person"]: place(who), bone: g.by.bone ?? "", shift: g.shift } : {}),
      ...(g.by && typeof g.by === "object" && "at" in g.by ? { at: add(g.by.at, g.shift) } : {}),
    }]
  })
  const text = JSON.stringify({ grips: all })
  if (!always && told.get(w) === text) return
  told.set(w, text)
  host.grips(text)
}
/** The wheel moves what the pointer holds along its line. Tells whether it holds something. */
export function wheel(w: World, turned_by: number): boolean {
  const held = w.s.grips.filter(g => g.by === "pointer")
  for (const g of held) {
    const t = g.cloth === null ? null : w.thing(g.cloth), far = t ? distance(w.s.camera.pose.eye, t.at) : 1
    g.nearer = Math.min(g.nearer - turned_by * WHEEL * far, Math.max(far - NEAREST, 0))
  }
  return held.length > 0
}

// --- Where it is

/** Takes over where each cloth is now, whether it lies still, and what slipped out of a grip. */
export function seeCloths(w: World): void {
  if (!w.s.things.some(t => t.cloth)) return
  for (const id of host.slips()) {
    const g = w.s.grips.find(g => g.id === id)
    if (!g) continue
    w.s.grips = w.s.grips.filter(x => x !== g)
    w.tale(`${g.of ?? "world"}.${g.name}`, `${g.cloth} slips out of ${g.name}`)
  }
  for (const c of host.cloths()) {
    const t = w.slots[c.thing]
    if (!t?.cloth || t.gone) continue
    t.at = c.at
    t.cloth.rests = c.rests
  }
}
/** The first cloth on a line, with the place, the way out of it, and the point of the cloth there. */
export function clothOn(w: World, from: V3, way: V3, far: number): { thing: ThingState; at: V3; meters: number; normal: V3; part: [number, number] } | null {
  if (!w.s.things.some(t => t.cloth)) return null
  const h = host.clothRay(from, add(from, scale(way, far))), thing = h && w.slots[h.thing]
  return h && thing && !thing.gone && thing.shown ? { thing, at: add(from, scale(way, h.share * far)), meters: h.share * far, normal: h.normal, part: h.part } : null
}
