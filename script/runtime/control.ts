/**
 * What the hands of a player do while the camera looks on from outside: keys that go by the camera, a pointer over the world, clicks,
 * and ways that the player walks by themselves. Each tick becomes an input as it is in first person, which world.ts carries out.
 */
import { hasPointer, isBodiless, looksOn, pointed } from "./camera.js"
import { wheel } from "./cloth.js"
import { host } from "./host.js"
import type { V3 } from "./host.js"
import { Refusal } from "./refusal.js"
import { RADIANS, add, ahead, clamp, distance, dot, flat, headingTo, scale, sub, turned, unit, wrapped } from "./vec.js"
import { REST } from "./world.js"
import type { Input, PersonState, ThingState, World } from "./world.js"

/** A way that the player walks by themselves, and what they use at its end. */
export interface Going { to: V3; near: number; use: string | null; run: boolean; way: V3[] | null; planned: number; held: number }
/** What the mouse is at: a point of the picture, how far it went since the last tick, the place in the world behind it, and the name of the thing or the person there. */
export interface PointerState { x: number; y: number; moved: [number, number]; at: V3 | null; over: string | null }

/** Radians a second that the player turns to where they go. */
const TURNS = 13
/** Radians that the camera of a game without a figure turns by for one key. */
const QUARTER = 45
/** Part of the picture at its edges that moves the camera there. */
const EDGE = 0.012

const heading = (v: V3): number => Math.atan2(v[0], -v[2])
const size = (v: V3): number => Math.hypot(v[0], v[2])

/** An input that goes along `way`, whose length is from 0 for standing to 1, with the eyes on `to` or else on the way. */
function along(w: World, i: Input, way: V3, to: number | null = null): Input {
  const p = w.s.player
  const much = Math.min(size(way), 1)
  const goal = to ?? (much > 0.05 ? heading(way) : p.heading)
  const yaw = wrapped(p.heading + clamp(wrapped(goal - p.heading), -TURNS * i.dt, TURNS * i.dt))
  const off = heading(way) - yaw
  return { ...i, yaw, pitch: p.pitch, ahead: much > 0.01 ? Math.cos(off) * much : 0, side: much > 0.01 ? Math.sin(off) * much : 0 }
}

/** Keeps the player of a view from the side in the lane that they began in. */
function inLane(w: World, way: V3): V3 {
  const c = w.s.camera
  const deep = ahead(c.turned * (Math.PI / 180)), right = ahead(c.turned * (Math.PI / 180) + Math.PI / 2)
  const now = dot(w.s.player.at, deep)
  c.lane ??= now
  const off = c.lane - now
  return add(scale(right, dot(way, right)), scale(deep, Math.abs(off) < 0.02 ? 0 : clamp(off * 3, -0.5, 0.5)))
}

/** The next part of the way that the player walks by themselves, or null at its end. */
function follow(w: World, g: Going, dt: number): V3 | null {
  const p = w.s.player
  const now = w.s.time
  if (flat(p.at, g.to) <= g.near) return null
  if (!g.way || g.held > 0.8 || now - g.planned > 3) {
    if (g.held > 1.6) return null
    g.way = host.way(p.at, g.to)
    g.planned = now
    if (!g.way) return null
  }
  while (g.way.length > 1 && flat(p.at, g.way[0]!) < 0.25) g.way.shift()
  const next = g.way[0]!
  if (g.way.length === 1 && flat(p.at, next) < 0.1) return null
  g.held = p.speed < 0.1 ? g.held + dt : Math.max(g.held - dt, 0)
  const last = g.way.length === 1 ? clamp(flat(p.at, next) / 0.5, 0.35, 1) : 1
  return scale(ahead(headingTo(p.at, next)), last)
}

/** Sends the player somewhere, to use something there or only to stand. Tells whether there is a way. */
export function send(w: World, to: V3, how: { near?: number; use?: string | null; run?: boolean } = {}): boolean {
  const way = host.way(w.s.player.at, to)
  w.s.going = way && { to, near: how.near ?? 0.12, use: how.use ?? null, run: how.run ?? false, way, planned: w.s.time, held: 0 }
  return way !== null
}

/** The nearest place to a point that someone can stand at. */
function ground(at: V3): V3 | null {
  for (const far of [0, 0.3, 0.6, 0.9, 1.3]) for (let k = 0; k < (far ? 8 : 1); k++) {
    const p = add(at, scale(ahead((k * Math.PI) / 4), far))
    const y = host.open(p[0], p[2])
    if (y !== null && Math.abs(y - at[1]) < 1.6) return [p[0], y, p[2]]
  }
  return null
}

/** How far a stick can turn, in radians, and still go the same way. Two keys beside each other are further apart. */
const SAME_WAY = 40 * RADIANS
/** What an input is in first person, whatever the camera is. */
export function steer(w: World, i: Input): Input {
  const { s } = w
  const p = s.player
  const c = s.camera
  if (s.cutscene || s.talk) {
    i = { ...REST, dt: i.dt, yaw: p.heading, pitch: p.pitch, by_yaw: true }
    if (s.talk && !s.going) { const x = w.person(s.talk.with); return x ? { ...along(w, i, [0, 0, 0], headingTo(p.at, x.at)), pitch: p.pitch * 0.9 } : i }
  }
  if (s.going) {
    if ((i.ahead || i.side || i.jump) && !s.cutscene) s.going = null
    else {
      const way = follow(w, s.going, i.dt)
      if (way) return along(w, { ...i, run: s.going.run || i.run }, c.view.name === "side" ? inLane(w, way) : way)
      const { use } = s.going
      s.going = null
      if (use && canReach(w, use)) { w.reachFor(use); return along(w, i, [0, 0, 0], headingTo(p.at, (w.thing(use) ?? w.person(use))!.at)) }
    }
  }
  if (!looksOn(w)) return i
  // A bot and a rule tell the way by a heading of their own.
  let by = i.yaw
  if (!i.by_yaw) {
    const held = Math.atan2(i.side, i.ahead)
    // A camera that changes on the way does not turn those around who hold a key or a stick.
    if (!i.ahead && !i.side) c.steer = null
    else if (!c.steer || Math.abs(wrapped(held - c.steer.way)) > SAME_WAY || c.view.name !== "fixed") c.steer = { way: held, yaw: c.pose.yaw }
    by = c.steer?.yaw ?? c.pose.yaw
  }
  let way = add(scale(ahead(by), i.ahead), scale(ahead(by + Math.PI / 2), i.side))
  if (c.view.name === "side") {
    way = inLane(w, way)
    if (!i.by_yaw && i.ahead > 0) i = { ...i, jump: true }
  }
  if (i.by_yaw) { const off = heading(way) - i.yaw, much = Math.min(size(way), 1); return { ...i, ahead: much > 0.01 ? Math.cos(off) * much : 0, side: much > 0.01 ? Math.sin(off) * much : 0 } }
  p.pitch = 0
  if (i.throw || p.act?.name === "throw") {
    const at = s.pointer?.at
    const [to, up] = at ? arc(w.eyes(p), at, w.hands.throws) : [p.heading, 0.35]
    const out = along(w, i, way, to)
    return { ...out, pitch: up }
  }
  // Someone who reaches for something looks there for a moment.
  const to = p.act && (p.act.name === "reach" || p.act.name === "take") && !size(way) && p.act.to ? headingTo(p.at, p.act.to) : null
  return along(w, i, way, to)
}

/** The heading and the angle that something is thrown with to come down at a point. */
export function arc(from: V3, at: V3, speed: number): [number, number] {
  const d = Math.max(flat(from, at), 0.2)
  const drop = at[1] - from[1]
  let best = 0, least = Infinity
  for (let a = -1; a < 1.2; a += 0.01) {
    const time = d / (speed * Math.cos(a))
    const miss = Math.abs((speed * Math.sin(a) + 1.2) * time - 4.905 * time * time - drop)
    if (miss < least - 1e-6) { least = miss; best = a }
  }
  return [headingTo(from, at), best]
}

// --- What the player can use

const isUsable = (w: World, x: ThingState | PersonState): boolean => "home" in x
  ? !x.holder && !x.gone && x.shown && (!!w.kindOf(x).carry || !!w.kindOf(x).on?.["use"] || !!w.kindOf(x).drives || !!w.kindOf(x).climb) && w.hint(x) !== null
  : x !== w.s.player && !!w.characterOf(x).on?.["use"] && w.hint(x) !== null
/** The place of something that is nearest to the player's eyes, and its middle. */
function nearest(w: World, x: ThingState | PersonState): { side: V3; middle: V3 } {
  const eyes = w.eyes(w.s.player)
  if (!("home" in x)) return { side: add(x.at, [0, 1.2, 0]), middle: add(x.at, [0, 1.2, 0]) }
  const [a, b, c] = w.map.sizeOf(x.model)
  const own = turned([-x.turn[0], -x.turn[1], -x.turn[2], x.turn[3]], sub(eyes, x.at))
  return { side: add(x.at, turned(x.turn, [clamp(own[0], -a / 2, a / 2), clamp(own[1], 0, b), clamp(own[2], -c / 2, c / 2)])), middle: add(x.at, turned(x.turn, [0, b / 2, 0])) }
}
function canReach(w: World, name: string): boolean {
  const x = w.thing(name) ?? w.person(name)
  if (!x || !isUsable(w, x)) return false
  const eyes = w.eyes(w.s.player), { side, middle } = nearest(w, x), past = "home" in x ? w.number(x) : -1
  if (flat(eyes, side) > w.hands.reach || distance(eyes, side) > w.hands.reach + 0.7) return false
  return [side, middle].some(to => { const hit = host.ray(eyes, to, past); return !hit || (1 - hit.share) * distance(eyes, to) < 0.12 })
}
/** What the player can use while the camera looks on: what the pointer is at, or the nearest thing around them, first of all before them. */
export function aimAround(w: World): string | null {
  if (w.s.cutscene || w.s.talk || isBodiless(w)) return null
  const over = w.s.pointer?.over
  if (over && canReach(w, over)) return over
  const p = w.s.player
  let best: string | null = null, least = Infinity
  for (const x of [...w.s.things, ...w.s.people]) {
    if (flat(x.at, p.at) > w.hands.reach + 1.5 || !isUsable(w, x)) continue
    const at = nearest(w, x).side
    const cost = flat(p.at, at) + Math.abs(wrapped(headingTo(p.at, at) - p.heading)) * 0.45
    if (cost < least && canReach(w, x.name)) { best = x.name; least = cost }
  }
  return best
}

// --- The pointer

/** Moves the pointer, and carries out a click with it. */
export function point(w: World, i: Input): void {
  const { s } = w
  if (!hasPointer(w)) { s.pointer = null; return }
  const [x, y] = i.pointer ?? (s.pointer ? [s.pointer.x, s.pointer.y] : [w.size[0] / 2, w.size[1] / 2]), was = s.pointer ?? { x, y }
  s.pointer = { x, y, moved: [(x - was.x) / w.size[0], (y - was.y) / w.size[1]], at: null, over: null }
  Object.assign(s.pointer, pointed(w, s.pointer.x, s.pointer.y))
  if (i.wheel && !wheel(w, i.wheel)) s.camera.wheel = clamp(s.camera.wheel * Math.exp(clamp(i.wheel * 0.01, -0.5, 0.5)), 0.45, 1.8)
  if (i.click && !s.talk) click(w, s.pointer)
}
function click(w: World, { at, over }: PointerState): void {
  const x = over ? w.thing(over) ?? w.person(over) : null
  const walks = w.files.game.player?.click_to_walk === true && !isBodiless(w)
  w.story.add(w.s.time, "click", `the player clicks at ${over ?? (at ? "the ground" : "nothing")}`)
  if (x) w.tell(x, "click", { by: w.playerFace })
  w.call(`${w.s.place}.click`, w.def.on?.["click"], { at: at && [...at], what: x && w.faceOf(x.name) })
  if (isBodiless(w) || w.s.cutscene || w.s.next) return
  if (x && isUsable(w, x)) {
    if (canReach(w, x.name)) { w.s.going = null; w.reachFor(x.name) } else if (walks) { const to = "home" in x ? w.map.before(x.name, w.s.player.at) : null; send(w, to ?? x.at, { near: to ? 0.15 : 1.1, use: x.name }) }
  } else if (walks && at) { const to = (x && "home" in x ? w.map.before(x.name, w.s.player.at) : null) ?? ground(at); if (to) send(w, to) }
}

/** Meters that the ground may be higher or lower a step further for a camera that moves over it. */
const STEP_UP = 1.2
const STEP_DOWN = 4
/** Moves the camera of a game whose player has no body. */
export function pan(w: World, i: Input): void {
  const { s } = w
  const c = s.camera
  const p = s.player
  const [x, y] = i.by_yaw || !s.pointer ? [0.5, 0.5] : [s.pointer.x / w.size[0], s.pointer.y / w.size[1]]
  const side = clamp(i.side + (x < EDGE ? -1 : x > 1 - EDGE ? 1 : 0), -1, 1), up = clamp(i.ahead + (y < EDGE ? 1 : y > 1 - EDGE ? -1 : 0), -1, 1)
  const by = i.by_yaw ? i.yaw : c.pose.yaw
  const way = unit(add(scale(ahead(by), up), scale(ahead(by + Math.PI / 2), side)))
  Object.assign(p, { velocity: [0, 0, 0], heading: i.yaw, pitch: clamp(i.pitch, -1.5, 1.5) })
  if (way[0] || way[2]) {
    const to = add(p.at, scale(way, c.view.far * c.wheel * 0.75 * (i.run ? 2 : 1) * i.dt))
    // It goes along the ground, over walls and gaps, and stays where the ground goes on nowhere.
    const below = (at: V3): number | null => { const y = host.floor([at[0], p.at[1] + STEP_UP, at[2]]); return y !== null && y > p.at[1] - STEP_DOWN ? y : null }
    const floor = below(to)
    if (floor !== null) p.at = [to[0], floor, to[2]]
    else if ([0.5, 1, 2, 4].some(far => below(add(to, scale(way, far))) !== null)) p.at = [to[0], p.at[1], to[2]]
  }
  if (i.use || i.throw) c.view = { ...c.view, turn: wrapped(((c.view.turn + (i.use ? QUARTER : -QUARTER)) * Math.PI) / 180) * (180 / Math.PI) }
}

/** Refuses what only a player with a body can do. */
export function needsBody(w: World, what: string): void { if (isBodiless(w)) throw new Refusal(`the player has no figure in this game, so they can't ${what}`, { example: 'player: { view: "above", figure: "Male_Adult_04" }' }) }
