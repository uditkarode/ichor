/**
 * What a line through the world meets, and what goes along such lines: shots, arrows and blasts. Everyone has a shape for that,
 * a body and a head, which comes from where they are and how they stand. So a test without a picture gives the same.
 */
import { EYES_LOW } from "./figures.js"
import { bodyOf } from "./animals.js"
import { clothOn } from "./cloth.js"
import { STUFFS, told } from "./facts.js"
import type { Stuff } from "./facts.js"
import { host } from "./host.js"
import type { Q4, V3 } from "./host.js"
import { Refusal } from "./refusal.js"
import { FLASH, offsetOf, removeThing, spawn } from "./spawn.js"
import { add, ahead, byHeading, byTilt, clamp, distance, dot, flat, headingTo, mix, RADIANS, scale, size, sub, times, turned, unit, wrapped } from "./vec.js"
import type { PersonState, ThingState, World } from "./world.js"
import { inHands } from "./worn.js"

/** A line and what it met: a thing, someone, or the level itself when both are null. */
export interface Struck { at: V3; normal: V3; meters: number; like: Stuff | null; thing: ThingState | null; person: PersonState | null; part: "head" | "body" | null }

/** Meters that a line goes when nobody says how far. */
export const FAR = 100

// --- The shapes of people

interface Capsule { from: V3; to: V3; radius: number }
interface Figure { body: Capsule; head: Capsule | null }

/** Someone as a body and a head. Someone who lies is one long shape on the ground. The trunk of an animal lies along the way that it looks, and is as far down as its eyes are. */
function figureOf(w: World, p: PersonState): Figure {
  const front = ahead(p.heading), animal = bodyOf(w, p), eyes = w.eyes(p)[1] - p.at[1], tall = w.sizeOf(p)
  if (animal) {
    const radius = animal.wide / 2, high = Math.max(animal.tall * eyes / animal.eyes - radius, radius), back = animal.long - animal.mouth - radius
    const head = add(p.at, add(scale(front, animal.mouth - radius), [0, Math.max(eyes, radius), 0]))
    return { body: { from: add(p.at, add(scale(front, -Math.max(back, 0)), [0, high, 0])), to: add(p.at, add(scale(front, animal.mouth / 2), [0, high, 0])), radius }, head: { from: head, to: head, radius } }
  }
  if (p.posture === "lies") return { body: { from: add(p.at, add(scale(front, -0.6 * tall), [0, 0.18, 0])), to: add(p.at, add(scale(front, 0.6 * tall), [0, 0.18, 0])), radius: 0.24 }, head: null }
  const low = clamp((1 - eyes / w.built(p).eyes) / (1 - EYES_LOW), 0, 1)
  const middle = add(p.at, scale(front, p.posture === "sits" ? 0 : 0.26 * low))
  const head = add(middle, [0, eyes + 0.03, 0])
  return { body: { from: add(p.at, [0, p.posture === "sits" ? 0.5 : 0.2, 0]), to: add(middle, [0, eyes - 0.38 * tall, 0]), radius: 0.21 }, head: { from: head, to: head, radius: 0.13 } }
}

/** Where a line from `from` along the unit vector `way` goes into a capsule: the meters up to there, and the way out of it. */
function into(c: Capsule, from: V3, way: V3, far: number): { meters: number; normal: V3 } | null {
  let best: { meters: number; normal: V3 } | null = null
  const take = (meters: number, middle: V3): void => { if (meters >= 0 && meters <= far && (!best || meters < best.meters)) best = { meters, normal: unit(sub(add(from, scale(way, meters)), middle)) } }
  const ball = (middle: V3): void => {
    const m = sub(from, middle), b = dot(m, way), k = b * b - dot(m, m) + c.radius * c.radius
    if (k >= 0) take(-b - Math.sqrt(k), middle)
  }
  ball(c.from)
  const axis = sub(c.to, c.from), long = size(axis)
  if (long < 1e-6) return best
  ball(c.to)
  const u = scale(axis, 1 / long), m = sub(from, c.from)
  const d = sub(way, scale(u, dot(way, u))), e = sub(m, scale(u, dot(m, u)))
  const a = dot(d, d), b = dot(e, d), k = b * b - a * (dot(e, e) - c.radius * c.radius)
  if (a > 1e-9 && k >= 0) {
    const meters = (-b - Math.sqrt(k)) / a, along = dot(m, u) + meters * dot(way, u)
    if (along >= 0 && along <= long) take(meters, add(c.from, scale(u, along)))
  }
  return best
}
const nearestOn = (c: Capsule, at: V3): V3 => { const axis = sub(c.to, c.from), long = dot(axis, axis); return long < 1e-9 ? c.from : add(c.from, scale(axis, clamp(dot(sub(at, c.from), axis) / long, 0, 1))) }

// --- Lines

/** What a line meets first. Those in `past` are not in its way, and neither are people when `people` is false. */
export function trace(w: World, from: V3, to: V3, past: readonly string[] = [], people = true): Struck | null {
  const way = unit(sub(to, from)), far = distance(from, to)
  if (far < 1e-6) return null
  let best: Struck | null = null
  let begin = 0
  let skipped = -1
  for (let i = 0; i < 6; i++) {
    const h = host.strike(add(from, scale(way, begin)), to, skipped)
    if (!h) break
    const meters = begin + h.share * (far - begin)
    const thing = h.thing >= 0 ? w.slots[h.thing] ?? null : null
    if (thing && past.includes(thing.name)) { skipped = thing.slot; begin = meters; continue }
    best = { at: add(from, scale(way, meters)), normal: h.normal, meters, like: STUFFS[h.kind] ?? null, thing, person: null, part: null }
    break
  }
  const cloth = clothOn(w, from, way, best?.meters ?? far)
  if (cloth && !past.includes(cloth.thing.name)) best = { at: cloth.at, normal: cloth.normal, meters: cloth.meters, like: "fabric", thing: cloth.thing, person: null, part: null }
  if (!people) return best
  for (let i = -1; i < w.s.people.length; i++) {
    const p = i < 0 ? w.s.player : w.s.people[i]!
    if (past.includes(p.name)) continue
    const least = best?.meters ?? far
    // Someone who is far from the line is not looked at closer.
    const x = p.at[0] - from[0], y = p.at[1] + 0.9 - from[1], z = p.at[2] - from[2]
    const along = Math.min(Math.max(x * way[0] + y * way[1] + z * way[2], 0), least)
    const dx = x - way[0] * along, dy = y - way[1] * along, dz = z - way[2] * along
    if (dx * dx + dy * dy + dz * dz > 1.7) continue
    const { body, head } = figureOf(w, p)
    for (const [part, c] of [["body", body], ["head", head]] as const) {
      const hit = c && into(c, from, way, best?.meters ?? far)
      if (hit) best = { at: add(from, scale(way, hit.meters)), normal: hit.normal, meters: hit.meters, like: "fabric", thing: null, person: p, part }
    }
  }
  return best
}

/** The point of someone or something that lines go to. */
export const aimPoint = (w: World, x: ThingState | PersonState): V3 => ("home" in x ? w.middle(x.name) : x.posture === "lies" ? add(x.at, [0, 0.18, 0]) : add(x.at, [0, (w.eyes(x)[1] - x.at[1]) * 0.75, 0]))
/** What is first on a line to something, which is the thing itself when nothing is before it. */
export function traceTo(w: World, from: V3, x: ThingState | PersonState, past: readonly string[], people: boolean): Struck | null {
  const to = aimPoint(w, x), h = trace(w, from, to, past, people)
  if (h || ("home" in x ? x.gone : !w.isThere(x))) return h
  // Something with a hole in its middle, or that nobody can strike.
  const back = unit(sub(from, to))
  return { at: to, normal: back, meters: distance(from, to), like: "home" in x ? STUFFS[host.madeOf(x.slot)] ?? null : "fabric", thing: "home" in x ? x : null, person: "home" in x ? null : x, part: "home" in x ? null : "body" }
}

/** What rules get of it. */
export const hitFor = (w: World, h: Struck | null): object | null => h && { at: [...h.at], normal: [...h.normal], meters: h.meters, like: h.like, part: h.part, what: h.person ?? h.thing ? w.shapeOf((h.person ?? h.thing)!) : null }

/** The box of a thing: the point of it that is nearest to another one. */
function nearestOf(w: World, t: ThingState, at: V3): V3 {
  const s = w.map.sizeOf(t.model)
  const [x, y, z] = turned([-t.turn[0], -t.turn[1], -t.turn[2], t.turn[3]], sub(at, t.at))
  return offsetOf(t.turn, [clamp(x, -s[0] / 2, s[0] / 2), clamp(y, 0, s[1]), clamp(z, -s[2] / 2, s[2] / 2)], t.at)
}
/** All solid things and people within some meters of a point, the nearest first. */
export function around(w: World, at: V3, meters: number): { x: ThingState | PersonState; meters: number }[] {
  const out: { x: ThingState | PersonState; meters: number }[] = []
  for (const t of w.s.things) {
    if (t.gone || t.holder || !t.shown || w.kindOf(t).body === "thin" || distance(t.at, at) > meters + 12) continue
    const d = distance(nearestOf(w, t, at), at)
    if (d <= meters) out.push({ x: t, meters: d })
  }
  for (const p of [w.s.player, ...w.s.people]) {
    if (flat(p.at, at) > meters + 1.2) continue
    const { body } = figureOf(w, p)
    const d = Math.max(distance(nearestOn(body, at), at) - body.radius, 0)
    if (d <= meters) out.push({ x: p, meters: d })
  }
  return out.sort((a, b) => a.meters - b.meters)
}

// --- Pushes

/** The least part of its speed that a blast has at its edge. */
const EDGE = 0.25
/** Pushes all that is loose away from a point and lets characters fall, but for those that a wall or something that stands is before. */
export function blast(w: World, at: V3, { meters, speed }: { meters: number; speed: number }): (ThingState | PersonState)[] {
  if (!(meters > 0) || !(speed >= 0)) throw new Refusal("a blast needs meters and a speed", { example: "world.blast(self.at, { meters: 4, speed: 8 })" })
  // From a little above the ground, which something that lies there would be behind otherwise.
  const from: V3 = add(at, [0, 0.25, 0])
  const reached: (ThingState | PersonState)[] = [], far = distance(at, w.s.player.at) / (meters * 2)
  w.rumble(1 - far, 0.35)
  for (const { x, meters: d } of around(w, at, meters)) {
    const middle: V3 = "home" in x ? offsetOf(x.turn, [0, w.map.sizeOf(x.model)[1] / 2, 0], x.at) : add(x.at, [0, x.posture === "lies" ? 0.3 : 1, 0])
    const h = host.strike(from, middle, "home" in x ? x.slot : -1)
    const before = h && h.thing >= 0 ? w.slots[h.thing] : null
    if (h && (!before || (w.kindOf(before).body ?? "still") === "still")) continue
    reached.push(x)
    const way = unit(add(unit(sub(middle, from)), [0, 0.45, 0]))
    const push = scale(way, speed * mix(1, EDGE, d / meters))
    if ("home" in x) { if (w.kindOf(x).body === "loose") w.push(x, push) } else if (x === w.s.player) host.shove(push)
    else w.fall(x, push)
  }
  return reached
}
/** Lets someone who was pushed slide, as far as there is open ground. */
export function slide(p: PersonState, dt: number): void {
  const v = p.pushed
  if (!v[0] && !v[2]) return
  const to = add(p.at, scale([v[0], 0, v[2]], dt)), ground = host.open(to[0], to[2])
  if (ground !== null && Math.abs(ground - p.at[1]) < 0.5) p.at = [to[0], ground, to[2]]
  const left = Math.exp(-5 * dt)
  p.pushed = Math.hypot(v[0], v[2]) * left < 0.05 || ground === null ? [0, 0, 0] : scale(v, left)
}

// --- What flies

export interface Flight { speed: V3; /** Whom it does not hit: who shot it. */ by: string | null }
export interface Stuck { to: string | null; at: V3; turn: Q4 }

const FALLS = 9.81
/** Meters from the player beyond which something that flies is of no use any more. */
const LOST = 200

/** The turn of something whose front goes along a way. */
export function along(way: V3): Q4 { return times(byHeading(Math.atan2(way[0], -way[2])), byTilt(Math.atan2(way[1], Math.hypot(way[0], way[2])))) }
/** Where a thing has to be for the middle of its front to be at a point. */
const byFront = (w: World, t: ThingState, front: V3, turn: Q4): V3 => { const s = w.map.sizeOf(t.model); return sub(front, turned(turn, [0, s[1] / 2, -s[2] / 2])) }
const frontOf = (w: World, t: ThingState): V3 => { const s = w.map.sizeOf(t.model); return offsetOf(t.turn, [0, s[1] / 2, -s[2] / 2], t.at) }

/** Moves on all that flies. Each goes along a line in one tick, so that nothing is too fast to meet what is in its way. */
export function fly(w: World, dt: number): void {
  if (!w.s.things.some(t => t.flight || t.stuck?.to)) return
  for (const t of [...w.s.things]) {
    if (t.gone) continue
    if (t.stuck?.to) { follow(w, t); continue }
    const f = t.flight
    if (!f) continue
    if (told(w.files, w.kindOf(t), t.model, "weight") !== 0) f.speed = add(f.speed, [0, -FALLS * dt, 0])
    const speed = size(f.speed), from = frontOf(w, t), turn = speed > 0.01 ? along(f.speed) : t.turn
    const to = add(from, scale(f.speed, dt))
    const h = trace(w, from, to, f.by ? [t.name, f.by] : [t.name])
    if (!h) {
      t.at = byFront(w, t, to, turn)
      t.turn = turn
      t.home = { at: t.at, turn }
      host.put(t.slot, t.at, turn)
      if (t.at[1] < -40 || distance(t.at, w.s.player.at) > LOST) removeThing(w, t)
      continue
    }
    // Something long goes in a little.
    const deep = w.map.sizeOf(t.model)[2]
    t.at = byFront(w, t, add(h.at, scale(unit(f.speed), deep > 0.25 ? Math.min(deep * 0.12, 0.08) : 0)), turn)
    t.turn = turn
    t.home = { at: t.at, turn }
    t.flight = null
    host.put(t.slot, t.at, turn)
    stick(w, t, h.person ?? h.thing)
    strike(w, t, h, speed)
  }
}
/** Tells the rules of something that flew and of what it met. */
function strike(w: World, t: ThingState, h: Struck, speed: number): void {
  const met = h.person ?? h.thing
  w.emit("knock", h.at, { loud: clamp(speed / 30, 0.1, 1) }, t.name)
  w.tell(t, "hit", { speed, at: [...h.at], normal: [...h.normal], part: h.part, other: met ? w.shapeOf(met) : null })
  if (met && !("home" in met && met.gone)) w.tell(met, "hit", { speed, at: [...h.at], normal: [...h.normal], part: h.part, other: w.shapeOf(t) })
}
/** The place and the turn that something which sticks goes along with. */
const frameOf = (x: ThingState | PersonState): { at: V3; turn: Q4 } => ("home" in x ? { at: x.at, turn: x.turn } : { at: x.at, turn: byHeading(x.heading) })
export function stick(w: World, t: ThingState, to: ThingState | PersonState | null): void {
  t.flight = null
  if ((w.kindOf(t).body ?? "still") !== "flying") host.body(t.slot, 3)
  if (!to) { t.stuck = { to: null, at: t.at, turn: t.turn }; return }
  const f = frameOf(to), back: Q4 = [-f.turn[0], -f.turn[1], -f.turn[2], f.turn[3]]
  t.stuck = { to: to.name, at: turned(back, sub(t.at, f.at)), turn: times(back, t.turn) }
}
function follow(w: World, t: ThingState): void {
  const s = t.stuck!, x = w.thing(s.to!) ?? w.person(s.to!)
  // It goes when what it is in does, and when someone lies on it.
  if (!x || ("home" in x ? x.gone : x.posture === "lies")) return removeThing(w, t)
  const f = frameOf(x), at = offsetOf(f.turn, s.at, f.at)
  if (at.every((v, i) => v === t.at[i])) return
  t.at = at
  t.turn = times(f.turn, s.turn)
  t.home = { at: t.at, turn: t.turn }
  host.put(t.slot, t.at, t.turn)
}

// --- Aiming

/** How something is made to be aimed: held as a rifle or as a pistol, the point of its model where shots leave it, and where the right hand and
 * the left one have it. */
export interface Aim { as: "rifle" | "pistol"; muzzle: V3; grip: V3; rest: V3 }

/** What someone aims at, since when, and when they shot last. */
export interface AimState { who: string | null; to: V3 | null; begun: number; shot: number; kick: number }

/** Seconds until something that is aimed is up, and until it is back and points there again after a shot. */
const RAISES = 0.28
const SETTLES = 0.16
const POINTS_AGAIN = 0.06
/** Meters from the eyes to the nearest point that both hands can aim at, and how far a wall draws them back. */
const NEAREST = 1.2
const DRAWN_BACK = 0.35
/** Degrees from the way that someone faces to the farthest that they aim. */
const TURNS = 75

/** The thing in someone's hand that is made to be aimed, or nothing. */
export function aimed(w: World, p: PersonState): ThingState | null {
  const t = p.items.length && !bodyOf(w, p) ? inHands(w, p) : null
  return t && w.kindOf(t).aim ? t : null
}
/** From there someone looks along what they aim with. */
const sightOf = (w: World, p: PersonState): V3 => (p === w.s.player ? w.eyes(p) : add(w.eyes(p), [0, -0.19, 0]))
/** The point that a character aims at. */
function goalOf(w: World, p: PersonState): V3 | null {
  const x = p.aim?.who ? w.person(p.aim.who) ?? w.thing(p.aim.who) : null
  return x ? aimPoint(w, x) : p.aim?.to ?? null
}
/** The way that someone aims, from their eyes. */
function wayOf(w: World, p: PersonState): V3 {
  if (p === w.s.player) return ahead(p.heading, w.s.player.pitch)
  const to = goalOf(w, p)
  return to ? unit(sub(to, sightOf(w, p))) : ahead(p.heading)
}
/** The camera behind the player, or their eyes. */
function viewFrom(w: World): V3 { return w.shoulder ? host.camera(w.s.player.heading, w.s.player.pitch, w.shoulder) : w.eyes(w.s.player) }

/** What someone aims at, up to `far` meters away. For the player it is what is in the middle of the picture, and for a character what the
 * thing in their hand points at. */
export function aim(w: World, p: PersonState, far = FAR, spread = 0): { way: V3; hit: Struck | null; from: V3 } {
  let way = wayOf(w, p)
  const loose = (v: V3): V3 => {
    if (!spread) return v
    const off = Math.sqrt(w.random()) * spread * RADIANS, turn = w.random() * 2 * Math.PI
    const side = unit(Math.abs(v[1]) > 0.99 ? [1, 0, 0] : [-v[2], 0, v[0]]), up = [side[1] * v[2] - side[2] * v[1], side[2] * v[0] - side[0] * v[2], side[0] * v[1] - side[1] * v[0]] as V3
    return unit(add(v, scale(add(scale(side, Math.cos(turn)), scale(up, Math.sin(turn))), Math.tan(off))))
  }
  const past = [p.name, ...p.items]
  const eyes = sightOf(w, p)
  if (p !== w.s.player) {
    const held = heldAim(w, p), goal = goalOf(w, p)
    // A shot goes along the barrel, but not through a wall that this is in.
    const begin = held && goal && held.much > 0 && !trace(w, eyes, held.bore, past, false) ? held.bore : eyes
    way = loose(goal ? unit(sub(goal, begin)) : way)
    return { way, from: begin, hit: trace(w, begin, add(begin, scale(way, far)), past) }
  }
  if (!w.shoulder) { way = loose(way); return { way, from: eyes, hit: trace(w, eyes, add(eyes, scale(way, far)), past) } }
  // The camera has a point in its middle, and the shot goes there from the hand. What is between the camera and the player is not in its way.
  const camera = viewFrom(w), begin = add(camera, scale(way, Math.max(dot(sub(eyes, camera), way), 0) + 0.1))
  const seen = trace(w, begin, add(begin, scale(way, far)), past)
  const from = add(eyes, [0, -0.2, 0])
  way = loose(unit(sub(seen?.at ?? add(begin, scale(way, far)), from)))
  return { way, from, hit: trace(w, from, add(from, scale(way, far)), past) }
}

/** Which part of the way up something has come that someone aims. It stays down while they face somewhere else. */
function raised(w: World, p: PersonState, way: V3): number {
  if (p === w.s.player) return 1
  if (!p.aim || p.posture === "lies") return 0
  return Math.abs(wrapped(headingTo([0, 0, 0], way) - p.heading)) > TURNS * RADIANS ? 0 : clamp((w.s.time - p.aim.begun) / RAISES, 0, 1)
}
/** Something that someone has in their hand to aim with: where it is once it is up, the place beside the hands where shots begin their way
 * along it, its muzzle, and which part of the way up it has come. */
export interface HeldAim { thing: ThingState; at: V3; turn: Q4; muzzle: V3; bore: V3; grip: V3; rest: V3; long: boolean; much: number }
export function heldAim(w: World, p: PersonState): HeldAim | null {
  const t = aimed(w, p)
  if (!t || p.posture === "lies") return null
  const a = p.aim, now = w.s.time, isPlayer = p === w.s.player, isEyes = isPlayer && w.s.camera.view.name === "eyes"
  const { as, muzzle, grip, rest } = w.kindOf(t).aim!, long = as === "rifle"
  const placed = (at: V3, turn: Q4, much: number): HeldAim => ({ thing: t, at, turn, much, muzzle: offsetOf(turn, muzzle, at), bore: offsetOf(turn, [muzzle[0], muzzle[1], 0], at), grip, rest, long })
  // The player aims at what is in the middle of the picture, and a character at what they were told.
  const line = isPlayer ? aim(w, p) : null, way = line?.way ?? wayOf(w, p), much = raised(w, p, way)
  if (much <= 0) return placed(p.at, [0, 0, 0, 1], 0)
  const from = line?.from ?? sightOf(w, p), told = isPlayer ? null : goalOf(w, p)
  const far = line ? line.hit?.meters ?? 40 : told ? distance(from, told) : 40
  const goal = add(from, scale(way, Math.max(far, NEAREST)))
  const since = a ? now - a.shot : 9
  const kick = (a?.kick ?? 0) * clamp(since / 0.012, 0.6, 1)
  const [, tall, deep] = w.map.sizeOf(t.model)
  const eyes = w.eyes(p), side = ahead(headingTo([0, 0, 0], way) + Math.PI / 2)
  // In front of the right shoulder. In the player's own eyes it is nearer to the middle, where they see it.
  const [right, on, up] = isEyes ? [long ? 0.16 : 0.12, long ? deep / 2 + 0.16 : 0.46, (long ? -0.19 : -0.15) - tall * 0.35] : [long ? 0.11 : 0.05, long ? 0.4 : 0.5, long ? -0.17 - tall * 0.3 : -0.1 - tall * 0.5]
  // A wall before them draws it back and down.
  const front = on - muzzle[2] + 0.04, wall = far > front + 0.6 ? null : trace(w, eyes, add(eyes, scale(way, front)), [p.name, ...p.items], false)
  const back = wall ? Math.min(front - wall.meters, DRAWN_BACK) : 0
  const near = add(add(eyes, scale(side, right)), add(scale(way, on - back - kick * Math.exp(-since / SETTLES) * 0.055), [0, up - back * 0.3, 0]))
  // The line along its barrel goes through the point, wherever the barrel is on it.
  let turn = along(unit(sub(goal, near)))
  for (let i = 0; i < 3; i++) turn = along(unit(sub(goal, offsetOf(turn, [muzzle[0], muzzle[1], 0], near))))
  return placed(near, times(turn, byTilt(kick * Math.exp(-since / POINTS_AGAIN) * (isEyes ? 5 : 7) * RADIANS)), much)
}
/** Whether what someone aims with points there by now. */
export const isOnTarget = (w: World, p: PersonState): boolean => (p === w.s.player ? aimed(w, p) !== null : !!p.aim && p.posture === "stands" && !p.act && !reloads(w, p) && aimed(w, p) !== null && raised(w, p, wayOf(w, p)) >= 1)

const needsAim = (p: PersonState): Refusal => new Refusal(`${p.name} has nothing in their hand that can be aimed`, { example: 'kinds/blaster.ts: export default kind({ model: "blaster", carry: true, aim: { as: "pistol", muzzle: [0, 0.13, -0.15], grip: [0, 0.05, 0.09], rest: [0, 0.04, 0.09] } }), and then player.give(world.spawn("blaster", { at: player.at }))' })

export interface Shot { spread?: number; kick?: number; far?: number; flash?: boolean }

/** What each shot does to who shoots: the light at the muzzle, and the kick of the hands and of the view. */
function fire(w: World, p: PersonState, how: Shot): NonNullable<ReturnType<typeof heldAim>> {
  const now = heldAim(w, p)
  if (!now || (p !== w.s.player && !p.aim)) throw aimed(w, p) ? new Refusal(`${p.name} aims at nothing yet`, { example: "self.aimAt(who) first, and self.shoot() when self.on_target is true" }) : needsAim(p)
  const kick = how.kick ?? 1
  p.reload = null
  p.aim = { who: null, to: null, begun: w.s.time, ...p.aim, shot: w.s.time, kick }
  if (p === w.s.player) {
    w.s.player.recoil += kick * 1.1 * RADIANS
    w.rumble(0.35 + kick * 0.25, 0.12)
  }
  if ((how.flash ?? true) && w.spares.things[FLASH]) {
    const roll = w.random() * Math.PI
    const turn = times(now.turn, [0, 0, Math.sin(roll), Math.cos(roll)])
    try { spawn(w, FLASH, { at: sub(now.muzzle, turned(turn, [0, 0.08, 0.13])), seconds: 0.045, turn }) } catch (e) { if (!(e instanceof Refusal)) throw e }
  }
  return now
}
/** Shoots along the line that someone aims along. Returns what it met. */
export function shoot(w: World, p: PersonState, how: Shot = {}): Struck | null {
  const line = aim(w, p, how.far, how.spread)
  fire(w, p, how)
  w.tale(`${p.name} shoots`, `${p.name} shoots${line.hit ? ` ${(line.hit.person ?? line.hit.thing)?.name ?? "the level"} from ${line.hit.meters.toFixed(1)} m` : ""}`)
  return line.hit
}
/** Lets something new fly from what someone aims with to where they aim. */
export function launch(w: World, p: PersonState, kind: string, speed: number, how: Shot & Record<string, unknown> = {}): any {
  if (w.files.kinds.get(kind) && w.files.kinds.get(kind)!.body !== "flying" && w.files.kinds.get(kind)!.body !== "loose") throw new Refusal(`${kind} can't fly: its kind is ${w.files.kinds.get(kind)!.body ?? "still"}`, { at: `kinds/${kind}`, example: 'body: "flying"' })
  const line = aim(w, p, FAR, how.spread)
  const { spread: _, kick: __, far: ___, flash: ____, ...rest } = how
  const { muzzle } = fire(w, p, { flash: false, ...how })
  // A wall can be nearer than the muzzle.
  const before = trace(w, line.from, muzzle, [p.name, ...p.items])
  const begin = before ? add(before.at, scale(before.normal, 0.03)) : muzzle
  const goal = line.hit && line.hit.meters > 0.8 ? line.hit.at : add(line.from, scale(line.way, 60))
  const way = unit(sub(goal, begin))
  const face = spawn(w, kind, { ...rest, at: begin })
  const t = w.stateOf(face) as ThingState
  const turn = along(way)
  w.place(t, byFront(w, t, begin, turn), turn)
  w.push(t, scale(way, speed))
  if (t.flight) t.flight.by = p.name
  return face
}

/** Seconds that it takes to fill something short and something long, as the recorded movements do. */
const FILLS = [2.5, 2.71] as const
/** Lets someone fill what they aim with. A shot breaks it off. */
export function reload(w: World, p: PersonState, seconds?: number): void {
  const t = aimed(w, p)
  if (!t) throw needsAim(p)
  p.reload = { begun: w.s.time, seconds: clamp(seconds ?? FILLS[w.kindOf(t).aim!.as === "rifle" ? 1 : 0], 0.3, 60) }
}
export const reloads = (w: World, p: PersonState): boolean => !!p.reload && p.posture !== "lies" && w.s.time < p.reload.begun + p.reload.seconds && aimed(w, p) !== null

/** Turns someone who aims at something and has nothing else to do. Returns whether they aim. */
export function facesAim(w: World, p: PersonState): number | null {
  if (!p.aim || (!p.aim.who && !p.aim.to)) return null
  if (p.aim.who && !w.person(p.aim.who) && (w.thing(p.aim.who)?.gone ?? true)) { p.aim = null; return null }
  return headingTo([0, 0, 0], wayOf(w, p))
}

/** Tells the engine who has something to aim with, and where that is. */
export function showAims(w: World): void {
  const out: number[] = []
  for (const p of [w.s.player, ...w.s.people]) {
    const a = p.items.length ? heldAim(w, p) : null
    if (a) out.push(p === w.s.player ? 1 : p.slot + 2, a.thing.slot, ...a.at, ...a.turn, ...a.grip, ...a.rest, a.long ? 1 : 0, a.much, ...w.eyes(p), w.s.time - (p.aim?.shot ?? -9), p.aim?.kick ?? 0)
  }
  if (out.length || w.aiming) host.aims(out)
  w.aiming = out.length > 0
}
