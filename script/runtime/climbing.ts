/** Ladders, vines and ropes, for the player and for characters, and ledges that the player pulls up to. */
import { host } from "./host.js"
import type { Q4, V3 } from "./host.js"
import { startAct } from "./moves.js"
import { Refusal } from "./refusal.js"
import { pullUpAt } from "./stances.js"
import type { StanceState } from "./stances.js"
import type { Input, PersonState, ThingState, World } from "./world.js"
import { add, ahead, clamp, dot, flat, headingOf, headingTo, scale, sub, turned, wrapped } from "./vec.js"

/** Someone who climbs. */
export interface ClimbState {
  on: string
  /** The side of it that they are on, in radians clockwise from its front as seen from above, meters from its middle to its right, and meters up. */
  round: number
  aside: number
  up: number
  /** Where a character goes: up or down. */
  rises: boolean
  /** The last steps to where they stand: from, to and when. */
  off: { from: V3; to: V3; begun: number; seconds: number } | null
  /** How they carried their body before, and the heading that the view goes to. */
  before: StanceState | null
  faces: number | null
  /** Whether they got on from above with a key that would take them up again, until they let go of it. */
  waits: boolean
}
/** The ladder that someone takes on their way, from the end where they get on to the other one. */
export interface Via { on: string; from: V3; to: V3; rises: boolean }

/** Meters from what they climb to the middle of their body. */
const BEFORE = 0.35
/** Meters a second, for those who climb and for those who hurry. */
const CLIMBS = 0.75
const HURRIES = 1.3
/** The hands are so far above the feet. */
const REACH = 1.0
/** Meters around the middle of someone. */
const HALF: V3 = [0.2, 0.75, 0.2]
/** The seconds in which nobody gets on again who jumped off. */
const FREE = 0.6
/** How high a ledge is at least that someone pulls up to. They jump on what is lower. */
const LOW_LEDGE = 0.7
/** Something thinner than this is climbed from any side. */
const ROPE = 0.2

const opposite = (q: Q4): Q4 => [-q[0], -q[1], -q[2], q[3]]
const has = new WeakMap<object, boolean>()
function any(w: World): boolean {
  let yes = has.get(w.files)
  if (yes === undefined) has.set(w.files, yes = [...w.files.kinds.values()].some(k => k.climb))
  return yes
}
const isThere = (w: World, t: ThingState): boolean => !!w.kindOf(t).climb && !t.gone && t.shown && !t.holder
const climbable = (w: World): ThingState[] => (any(w) ? w.s.things.filter(t => isThere(w, t)) : [])
const isRope = ([wide, , deep]: V3): boolean => wide < ROPE && deep < ROPE

/** Where someone is who climbs, and the heading to what they climb. */
function placeOf(w: World, t: ThingState, c: Pick<ClimbState, "round" | "aside" | "up">): { at: V3; heading: number } {
  const [, , deep] = w.map.sizeOf(t.model), far = BEFORE + deep / 2
  const at = add(t.at, turned(t.turn, [Math.cos(c.round) * c.aside + Math.sin(c.round) * far, c.up, Math.sin(c.round) * c.aside - Math.cos(c.round) * far]))
  return { at, heading: wrapped(headingOf(t.turn) + c.round + Math.PI) }
}
/** The side of something that a point is on, and how far aside. */
function sideOf(w: World, t: ThingState, at: V3): { round: number; aside: number; far: number; up: number } {
  const dims = w.map.sizeOf(t.model), [x, up, z] = turned(opposite(t.turn), sub(at, t.at))
  if (isRope(dims)) return { round: Math.atan2(x, -z), aside: 0, far: Math.hypot(x, z), up }
  const round = z > 0 ? Math.PI : 0, most = Math.max(dims[0] / 2 - 0.25, 0), side = z > 0 ? -x : x
  return { round, aside: clamp(side, -most, most), far: Math.abs(side) > dims[0] / 2 + 0.25 ? Infinity : Math.abs(z) - dims[2] / 2, up }
}
const fits = (at: V3, past: number): boolean => !host.overlaps({ at: [at[0], at[1] + 1.05, at[2]], half: HALF, turn: 0 }, past).length
/** Where someone stands who leaves something at its upper end: ahead of them, to a side, or behind them. */
function above(w: World, t: ThingState, c: Pick<ClimbState, "round" | "aside" | "up">, lowest: number, highest: number): V3 | null {
  const { at, heading } = placeOf(w, t, c), [, , deep] = w.map.sizeOf(t.model)
  for (const [turn, far] of [[0, BEFORE + deep + 0.4], [0, BEFORE + deep + 0.75], [Math.PI / 2, 0.75], [-Math.PI / 2, 0.75], [Math.PI, 0.55]] as const) {
    const to = add(at, scale(ahead(heading + turn), far)), y = host.top([to[0], at[1] + highest + 0.25, to[2]])
    if (y === null || y - at[1] < lowest || y - at[1] > highest) continue
    if (fits([to[0], y, to[2]], t.slot)) return [to[0], y, to[2]]
  }
  return null
}
/** The highest that feet get on something. */
const highestOn = (w: World, t: ThingState): number => Math.max(w.map.sizeOf(t.model)[1] - REACH, 0.2)

/** Both ends of something that is climbed: where someone gets on below, and where they get off above. */
export function endsOf(w: World, t: ThingState): { low: V3; high: V3 | null; round: number } | null {
  const dims = w.map.sizeOf(t.model), top = highestOn(w, t)
  let best: { low: V3; high: V3 | null; round: number } | null = null
  for (const round of isRope(dims) ? [0, Math.PI / 2, Math.PI, -Math.PI / 2] : [Math.PI, 0]) {
    const { at } = placeOf(w, t, { round, aside: 0, up: 0 }), y = host.top([at[0], at[1] + 0.6, at[2]])
    if (y === null || at[1] - y > 1.2 || !fits([at[0], y, at[2]], t.slot)) continue
    const low: V3 = [at[0], y, at[2]], high = above(w, t, { round, aside: 0, up: top }, -0.1 - Math.max(top - 0.6, 0), REACH + 0.4)
    if (high) return { low, high, round }
    best ??= { low, high, round }
  }
  return best
}

/** Someone begins to climb something from where they are. */
export function getOn(w: World, p: PersonState, t: ThingState, rises = true): void {
  const { round, aside, up } = sideOf(w, t, p.at), ends = endsOf(w, t), top = highestOn(w, t)
  // From above they get on the side that has the way down.
  const down = up > top + 0.1
  const c: ClimbState = { on: t.name, round: down && ends ? ends.round : round, aside: down && ends ? 0 : aside, up: clamp(up, 0.02, top), rises: down ? false : rises, off: null, before: p.stance, faces: null, waits: down || (p === w.s.player && !w.s.player.grounded) }
  const { at, heading } = placeOf(w, t, c)
  c.faces = heading
  c.off = { from: [...p.at], to: at, begun: w.s.time, seconds: down ? 0.5 : 0.18 }
  p.climbs = c
  p.stance = { name: "climb", begun: w.s.time, about: null, to: null }
  p.speed = p.side = 0
  p.sneaks = false
  w.tale(`${p.name} climbs ${t.name}`)
}
/** Someone does not climb any more. A player who jumps off gets `push`. */
function letGo(w: World, p: PersonState, push: V3 | null): void {
  const c = p.climbs!
  p.climbs = null
  p.stance = c.before
  p.free = w.s.time + (push ? FREE : 0.15)
  if (p !== w.s.player) return
  host.ride(null)
  if (push) { host.standAs(p.at, push, false) } else host.stand(p.at)
}

/** Moves someone on who climbs, `much` from -1 for down to 1 for up. Returns whether they still climb. */
function climbOn(w: World, p: PersonState, much: number, fast: boolean, dt: number): boolean {
  const c = p.climbs!, t = w.thing(c.on), now = w.s.time
  if (!t || !w.kindOf(t).climb || t.gone) { p.at[1] = host.top(add(p.at, [0, 0.3, 0])) ?? p.at[1]; letGo(w, p, null); return false }
  if (c.off) {
    const part = clamp((now + dt - c.off.begun) / c.off.seconds, 0, 1), { from, to } = c.off
    // Up first, and then over the edge.
    const rise = Math.min(part * 1.5, 1), on = to[1] > from[1] + 0.05 ? clamp(part * 1.6 - 0.6, 0, 1) : Math.min(part * 1.4, 1), lift = to[1] < from[1] ? clamp(part * 1.6 - 0.6, 0, 1) : rise
    p.at = [from[0] + (to[0] - from[0]) * on, from[1] + (to[1] - from[1]) * lift, from[2] + (to[2] - from[2]) * on]
    if (part < 1) return true
    c.off = null
    if (c.up < 0) { letGo(w, p, null); return false }
    return true
  }
  const top = highestOn(w, t), before = c.up, step = clamp(much, -1, 1) * (fast ? HURRIES : CLIMBS) * dt
  c.up = clamp(c.up + step, 0, top)
  const { at } = placeOf(w, t, c)
  p.at = at
  w.tread(p, Math.abs(c.up - before) * 1.6, 0.6)
  if (step > 0) {
    // Onto the floor that they came up to, as soon as their feet are nearly there, or from the end of it.
    const to = c.up >= top ? above(w, t, c, -0.1, REACH + 0.4) : Math.floor(c.up / 0.12) !== Math.floor(before / 0.12) ? above(w, t, c, -0.05, 0.3) : null
    if (to && to[1] > (host.top([at[0], t.at[1] + 0.6, at[2]]) ?? -Infinity) + 0.4) { c.off = { from: [...at], to, begun: w.s.time, seconds: 0.45 + Math.max(to[1] - at[1], 0) * 0.45 }; c.up = -1 }
  } else if (step < 0) {
    const y = host.top([at[0], at[1] + 0.5, at[2]])
    if (y !== null && at[1] - y < (c.up === 0 ? 1.2 : 0.03)) { p.at = [at[0], y, at[2]]; letGo(w, p, null); return false }
  }
  return true
}

/** The part of a tick in which the player climbs or pulls up. Returns whether that is what they do. */
export function climb(w: World, i: Input): boolean {
  const p = w.s.player, c = p.climbs
  if (p.act?.name === "pull_up" && p.act.to) {
    const since = w.s.time + i.dt - p.act.begun, { up, ahead: on } = pullUpAt(since), way = p.act.aside ?? ahead(p.heading)
    p.at = add(add(p.act.to, scale(way, on)), [0, up, 0])
    if (since >= p.act.seconds * 0.8) { p.act = null; host.ride(null); host.stand(p.at); return true }
    hang(w, p, headingTo([0, 0, 0], way), -1)
    return true
  }
  if (!c) return false
  const t = w.thing(c.on)
  if (i.jump && !c.off && t) {
    const away = ahead(placeOf(w, t, c).heading), look = ahead(p.heading), way = dot(look, away) > 0.3 ? scale(away, -1) : look
    letGo(w, p, [way[0] * 2.6, 2.4, way[2] * 2.6])
    return true
  }
  if (c.waits && i.ahead <= 0) c.waits = false
  if (!climbOn(w, p, c.waits ? 0 : i.ahead, i.run, i.dt)) return true
  if (c.faces !== null) {
    const left = wrapped(c.faces - p.heading)
    p.heading = wrapped(p.heading + clamp(left, -7 * i.dt, 7 * i.dt))
    if (Math.abs(left) < 0.03) c.faces = null
  }
  hang(w, p, t ? placeOf(w, t, c).heading : p.heading, t ? t.slot : -1)
  return true
}
function hang(w: World, p: PersonState, heading: number, thing: number): void {
  const x = w.s.player
  x.velocity = [0, 0, 0]
  x.grounded = true
  x.height += (1.6 - x.height) * 0.15
  host.ride({ thing, at: p.at, heading, eyes: x.height, back: -1, up: 0 })
}

/** After the player walked: they get on what they walk against, and what they fall past they catch. Returns whether they climb now. */
export function catchOn(w: World, i: Input): boolean {
  const p = w.s.player
  if (w.s.time < (p.free ?? 0) || (p.grounded && i.ahead <= 0) || p.act?.name === "pull_up") return false
  for (const t of climbable(w)) {
    const [wide, tall, deep] = w.map.sizeOf(t.model)
    if (flat(t.at, p.at) > Math.hypot(wide, tall * 0.6, deep) + 1) continue
    const s = sideOf(w, t, p.at)
    // Whoever stands above gets on when it goes on past the edge.
    if (s.up < -0.4 || s.up > highestOn(w, t) + (p.grounded ? -0.2 : 0.8) && !(p.grounded && s.up < tall + 0.1)) continue
    const toward = dot(ahead(p.heading), ahead(placeOf(w, t, { round: s.round, aside: s.aside, up: 0 }).heading))
    if (p.grounded ? s.far < 0.42 && toward > 0.75 || s.far < 0.1 && s.up > tall - 0.3 : s.far < 0.75 && p.velocity[1] < -0.4) { getOn(w, p, t); return true }
  }
  return false
}

/** The player pulls up on the edge before them. Returns whether there is one that they get to. */
export function pullUpHere(w: World, highest: number): boolean {
  const p = w.s.player, way = ahead(p.heading)
  if (!(highest > 0) || (p.swims ? p.swims.under : p.stance || !p.grounded)) return false
  for (const far of [0.2, 0.35, 0.5, 0.65, 0.8]) {
    const over = add(p.at, scale(way, far + 0.28)), y = host.top([over[0], p.at[1] + highest + 0.3, over[2]])
    if (y === null || y - p.at[1] < LOW_LEDGE || y - p.at[1] > Math.min(highest, 2.2)) continue
    // The wall below the edge is right before them, and there is room above both places.
    const hit = host.ray(add(p.at, [0, y - p.at[1] - 0.12, 0]), add(over, [0, y - p.at[1] - 0.12, 0])), to: V3 = [over[0], y, over[2]]
    if (!hit || !fits(to, -1) || host.ray(add(p.at, [0, 0.5, 0]), [p.at[0], y + 1.5, p.at[2]])) continue
    if (p.swims) { p.stance = p.swims.before; p.swims = null }
    startAct(w, p, "pull_up", { to })
    // A lower edge is a later part of the same movement.
    let since = 0
    while (pullUpAt(since).up < p.at[1] - y) since += 0.02
    p.act!.begun = w.s.time - since
    p.act!.aside = way
    return true
  }
  return false
}

// --- Characters

/** A character who climbs goes on with it. Returns whether they still do. */
export function climbs(w: World, p: PersonState, dt: number): boolean {
  const c = p.climbs!
  if (!climbOn(w, p, c.rises ? 1 : -1, p.task.run, dt)) return false
  const t = w.thing(c.on)
  if (t) p.heading = placeOf(w, t, c).heading
  if (!c.off && t && c.rises && c.up >= highestOn(w, t)) { c.rises = false }
  return true
}
/** The first thing to climb on the way from one place to another, when nobody can walk all of it. */
export function onward(w: World, from: V3, to: V3): Via | null {
  const all = climbable(w).flatMap(t => { const e = endsOf(w, t); return e?.high ? [{ on: t.name, from: e.low, to: e.high, rises: true }, { on: t.name, from: e.high, to: e.low, rises: false }] : [] }) as Via[]
  let now: { at: V3; first: Via | null }[] = [{ at: from, first: null }]
  let used = new Set<string>()
  for (let deep = 0; deep < 4 && now.length; deep++) {
    const taken = new Set(used)
    const next: typeof now = []
    for (const { at, first } of now) for (const v of all) {
      if (used.has(v.on) || !leads(at, v.from)) continue
      if (leads(v.to, to)) return first ?? v
      next.push({ at: v.to, first: first ?? v })
      taken.add(v.on)
    }
    used = taken
    now = next
  }
  return null
}
/** The way over the ground from one place to another. Where there are ladders, a way that ends below or above the other place is none. */
export function wayTo(w: World, from: V3, to: V3): V3[] | null {
  const way = host.way(from, to), last = way?.at(-1)
  return last && any(w) && (Math.abs(last[1] - to[1]) > 1.2 || flat(last, to) > 0.8) ? null : way
}
/** Whether someone can walk from one place to another: over the ground of the place, or straight over something as flat as a platform. */
export const leads = (from: V3, to: V3): boolean => flat(from, to) < 0.35 && Math.abs(from[1] - to[1]) < 0.5 || (Math.abs((host.open(to[0], to[2]) ?? Infinity) - to[1]) < 0.6 && Math.abs((host.open(from[0], from[2]) ?? Infinity) - from[1]) < 0.6 && host.way(from, to) !== null) || isStraight(from, to)
/** Whether nothing is in the way and no step on a straight line between two places. */
export function isStraight(from: V3, to: V3): boolean {
  const far = flat(from, to), n = Math.max(Math.ceil(far / 0.3), 1)
  if (far > 30 || Math.abs(from[1] - to[1]) > 2) return false
  let y = from[1]
  for (let k = 1; k <= n; k++) {
    const at = add(from, scale(sub(to, from), k / n)), ground = host.top([at[0], y + 0.6, at[2]])
    if (ground === null || Math.abs(ground - y) > 0.36) return false
    y = ground
    if (!fits([at[0], y, at[2]], -1)) return false
  }
  return Math.abs(y - to[1]) < 0.5
}

/** What `getOn` needs, for `use` and for rules. */
export function climbOnto(w: World, p: PersonState, t: ThingState): void {
  if (!w.kindOf(t).climb) throw new Refusal(`nobody can climb ${t.name}`, { at: `kinds/${t.kind}`, example: "climb: true" })
  if (p.climbs) return
  getOn(w, p, t)
}
