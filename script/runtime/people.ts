/** How characters carry out their tasks: ways over the ground, turns, and what they do at the end of them. */
import { host } from "./host.js"
import type { Q4, V3 } from "./host.js"
import { actOf, alongside, bodyOf, CALLS, mouthOff, roomOf, speedsOf } from "./animals.js"
import { needSeat } from "./facts.js"
import { ANYBODY } from "./figures.js"
import { between, CHAIR_FRONT, handle, isLarge, KNOCKS, middleOf, pointOf, standOff, startAct, touches, WHOLE } from "./moves.js"
import type { ActState } from "./moves.js"
import type { PersonState, ThingState, World } from "./world.js"
import { add, ahead, byHeading, clamp, distance, dot, flat, headingTo, RADIANS, scale, turned, sub, unit, wrapped } from "./vec.js"
import { short } from "./story.js"
import { facesAim } from "./shots.js"
import { mostOf, pullUpAt, secondsOf } from "./stances.js"
import { climbs, getOn, isStraight, onward, wayTo } from "./climbing.js"
import type { Via } from "./climbing.js"
import { getIn, rideOn } from "./vehicles.js"
import type { Route } from "./vehicles.js"

export type TaskName = "goTo" | "follow" | "flee" | "patrol" | "lookAt" | "lookAround" | "sit" | "stand" | "fall" | "use" | "pickUp" | "putDown" | "handOver" | "throw" | "knock" | "act" | "wait" | "getIn" | "getOut" | "drive" | "none"
export interface TaskState {
  name: TaskName
  begun: number
  run: boolean
  sneak: boolean
  /** Where a way goes to, whom or what it is about, and how near is near enough. */
  to: V3 | null
  who: string | null
  from: V3 | null
  distance: number
  until: number
  heading: number
  /** Which spot of a patrol is next, or how far a task is that has parts. */
  step: number
  /** The thing in their hands that it is about, where that goes to, and the gesture. */
  what: string | null
  place: { at: V3; turn: Q4 } | null
  gesture: string | null
  cloth?: ActState["cloth"]
  /** The corners that are left, and when they were worked out. */
  way: V3[] | null
  planned: number
  /** Seconds without getting on. */
  held: number
  /** For someone who drives, and for someone whose way goes up or down a ladder. */
  route?: Route
  via?: Via | null
}
export const resting = (time: number): TaskState => ({ name: "none", begun: time, run: false, sneak: false, to: null, who: null, from: null, distance: 0, until: 0, heading: 0, step: 0, what: null, place: null, gesture: null, way: null, planned: -1, held: 0 })

/** Radians a second that someone turns at most, and how fast they get there. */
const SPIN = 150 * RADIANS
const SPIN_UP = 620 * RADIANS
/** Meters a second for each second, for someone who begins to walk, to run, and who stops. */
const WALK_UP = 2.6
const RUN_UP = 5
const STOPS = 4
const NEAR = 0.2
/** From here on something is used without a step, how far away someone stands to knock and to hand something over, and how far
 * apart people keep. */
const ARM = 0.9
const KNOCKS_FROM = 0.62
const BETWEEN = 0.95
const APART = 0.65
/** From here on nobody is walked around. */
const ASIDE_FROM = 1.4
/** Meters a second of the last small steps to a place. */
const SMALL_STEPS = 0.7
/** Meters a second of a person, for what their character does not say. */
const PACES = { walk: 1.3, trot: 1.3, run: 3.6, sneak: 0.9 }
/** Animals trot when they have farther to go than this. */
const TROTS_FROM = 2.5
/** Seconds without a way until it is told that someone who follows is stuck. */
const GIVES_UP = 2
/** From where someone stands to where they stand after a fall without a push. */
const FALLS = 0.2

/** Turns someone towards a heading. Returns how much is left. */
export function turn(p: PersonState, to: number, dt: number): number {
  const off = wrapped(to - p.heading)
  // As fast as they can still stop at the end of it.
  const want = Math.sign(off) * Math.min(SPIN, Math.sqrt(2 * SPIN_UP * 0.7 * Math.abs(off)))
  p.spin += clamp(want - p.spin, -SPIN_UP * dt, SPIN_UP * dt)
  if (Math.abs(off) <= Math.max(Math.abs(p.spin) * dt, 0.002)) { p.heading = wrapped(to); p.spin = 0; return 0 }
  p.heading = wrapped(p.heading + p.spin * dt)
  return Math.abs(wrapped(to - p.heading))
}

export function halt(p: PersonState, dt: number): void {
  const v = Math.hypot(p.speed, p.side)
  const left = v > 0 ? Math.max(v - STOPS * dt, 0) / v : 0
  p.speed *= left
  p.side *= left
}

/** Whether someone who stands still has room there. They can be nearer to things than those who walk. `past` is the number of
 * a thing that does not count. */
function fits(w: World, p: PersonState, to: V3, past = -1): boolean {
  const body = bodyOf(w, p)
  const half: V3 = body ? roomOf(body) : [0.17, 0.9, 0.17]
  return !host.overlaps({ at: [to[0], p.at[1] + half[1] + 0.05, to[2]], half, turn: p.heading }, past).length
}

/** Small steps to a place near by, in any direction. Returns how far it is. */
function glide(p: PersonState, to: V3, dt: number): number {
  const d = flat(p.at, to)
  const right = p.heading + Math.PI / 2
  const way = scale(unit([to[0] - p.at[0], 0, to[2] - p.at[2]]), d < 0.015 ? 0 : Math.min(SMALL_STEPS, Math.sqrt(2 * d)))
  p.speed += clamp(dot(way, ahead(p.heading)) - p.speed, -STOPS * dt, STOPS * dt)
  p.side += clamp(dot(way, ahead(right)) - p.side, -STOPS * dt, STOPS * dt)
  const at = add(p.at, add(scale(ahead(p.heading), p.speed * dt), scale(ahead(right), p.side * dt)))
  p.at = [at[0], host.open(at[0], at[2]) ?? p.at[1], at[2]]
  return d
}

/** Goes on along a way to `to`, up and down ladders too. Returns "there", "on" or "stuck". */
function walk(w: World, p: PersonState, to: V3, near: number, dt: number): "there" | "on" | "stuck" {
  const t = p.task
  if (t.via) {
    const { via } = t, how = walkTo(w, p, via.from, 0.15, dt), ladder = w.thing(via.on)
    if (how === "on" && ladder) return how
    t.via = t.way = null
    if (how === "there" && ladder) getOn(w, p, ladder, via.rises)
    return how === "stuck" ? how : "on"
  }
  const how = walkTo(w, p, to, near, dt)
  if (how !== "stuck") return how
  t.via = onward(w, p.at, to)
  return t.via ? "on" : how
}
/** The same over the ground alone. */
function walkTo(w: World, p: PersonState, to: V3, near: number, dt: number): "there" | "on" | "stuck" {
  const t = p.task
  const now = w.s.time
  const body = bodyOf(w, p)
  if (flat(p.at, to) <= near) { t.way = null; return "there" }
  const last = t.way?.at(-1)
  // A goal that moves needs a new way now and then, and so does someone who does not get on.
  if (!t.way || (last && flat(last, to) > 0.5 && now - t.planned > 0.4) || t.held > 0.8) {
    if (t.held > 0.8) t.held = 0
    t.way = wayTo(w, p.at, to) ?? (p.free !== undefined && isStraight(p.at, to) ? [to] : null)
    t.planned = now
    if (!t.way) return "stuck"
  }
  while (t.way.length > 1 && flat(p.at, t.way[0]!) < 0.3) t.way.shift()
  const next = t.way[0]
  if (!next || (t.way.length === 1 && flat(p.at, next) < Math.max(near, 0.1))) { t.way = null; return "there" }
  let left = 0
  let from = p.at
  for (const c of t.way) { left += flat(from, c); from = c }
  // Others, and what lies on the floor, are walked around on the side where they are not.
  let way = headingTo(p.at, next)
  let slow = 1
  const pass = (at: V3, wide: number): number => {
    const d = flat(p.at, at) - wide
    if (d > ASIDE_FROM) return 9
    const off = wrapped(headingTo(p.at, at) - way)
    if (Math.abs(off) > 1.2) return 9
    way -= (off >= 0 ? 1 : -1) * 0.9 * (1 - Math.max(d, 0) / ASIDE_FROM)
    return d
  }
  const meet = (o: PersonState): void => { if (o !== p && o.name !== t.who && pass(o.at, 0) < APART) slow = 0.35 }
  meet(w.s.player)
  // Most people of a crowd are too far to the east or the west alone.
  const x = p.at[0]
  for (const o of w.s.people) { const east = o.at[0] - x; if (east < ASIDE_FROM && east > -ASIDE_FROM) meet(o) }
  for (const o of w.looseNear(p.at)) {
    if (o.name === t.who || flat(p.at, o.at) > 2.5) continue
    const [wide, tall, deep] = w.map.sizeOf(o.model)
    const half = Math.hypot(wide, deep) / 2
    if (tall > 0.12 && Math.abs(o.at[1] - p.at[1]) < 0.5 && flat(o.at, next) > half + 0.3) pass(o.at, half)
  }
  p.side = 0
  const off = turn(p, way, dt)
  p.sneaks = t.sneak
  // Whoever has to turn far does that first, on the spot.
  const own = w.characterOf(p), usual = body ? speedsOf(body) : PACES
  const walks = own.walk ?? usual.walk, runs = own.run ?? usual.run
  const pace = Math.min(t.sneak ? own.sneak ?? usual.sneak : t.run ? runs : body && t.name === "follow" ? alongside(speedOf(w, t.who!), left - near, walks, runs) : body && left > TROTS_FROM && own.walk === undefined ? usual.trot : walks, mostOf(p)) * clamp((1.25 - off) / 0.7, 0, 1) * slow
  const up = t.run || (body && t.name === "follow") ? RUN_UP : WALK_UP
  const most = Math.min(pace, Math.sqrt(2 * up * Math.max(left - near, 0)) + 0.15)
  p.speed += clamp(most - p.speed, -(up + STOPS) * dt, up * dt)
  const at = add(p.at, scale(ahead(p.heading), p.speed * dt))
  const ground = host.open(at[0], at[2])
  if (ground === null) {
    // Off the open ground, as beside a corner: straight to the next corner of the way.
    const straight = add(p.at, scale(ahead(headingTo(p.at, next)), Math.min(p.speed * dt, 0.03)))
    p.at = [straight[0], host.open(straight[0], straight[2]) ?? p.at[1], straight[2]]
    t.held += dt * 2
    return "on"
  }
  t.held = (off < 0.5 && p.speed < 0.05) || slow < 1 ? t.held + dt : Math.max(t.held - dt, 0)
  w.tread(p, flat(p.at, at), t.sneak ? 0.12 : t.run ? 3 : 1)
  p.at = [at[0], ground, at[2]]
  return "on"
}

const speedOf = (w: World, who: string): number => { const x = w.person(who); return x ? Math.hypot(x.speed, x.side) : 0 }

export function finish(w: World, p: PersonState): void {
  const name = p.task.name
  p.task = resting(w.s.time)
  p.sneaks = false
  w.tell(p, "done", { task: name })
}
export function giveUp(w: World, p: PersonState): void {
  const { task } = p
  p.task = resting(w.s.time)
  p.sneaks = false
  tellStuck(w, p, task)
}
/** Tells that someone does not get where a task sends them. */
function tellStuck(w: World, p: PersonState, { name, to, who }: TaskState): void {
  const goal = to ?? (who ? (w.thing(who) ?? w.person(who))?.at ?? null : null)
  const what = `${p.name} is stuck`
  // Rules can send someone there again at once, and what is in the way takes a while to find.
  const again = w.story.has(what, w.s.time - 1)
  const guilty = goal && !again && !host.way(p.at, goal) ? w.blockers(p.at, goal) : []
  if (!again) w.story.add(w.s.time, what, `${what} at ${short(p.at)}, in the task ${name}${guilty.length ? `: ${guilty.join(" and ")} ${guilty.length > 1 ? "are" : "is"} in the way` : ""}`)
  w.tell(p, "stuck", { task: name })
}

/** Whether a hand gets from someone at `at` to `hand` past other things than the one it is about. */
const isFree = (w: World, about: string | null, at: V3, hand: V3): boolean =>
  (host.ray(add(at, [0, 1.1, 0]), [hand[0], at[1] + 1.1, hand[2]], about ? w.numberOf(about) : -1)?.share ?? 1) > 0.7

/** Open ground beside a point, the nearest to where someone is that they can get to and that their hand gets there from. */
function beside(w: World, p: PersonState, at: V3): V3 | null {
  const all: V3[] = []
  for (const far of [0.45, 0.65, 0.85, 1.05]) for (let k = 0; k < 12; k++) {
    const to = add(at, scale(ahead((k / 6) * Math.PI), far))
    const ground = host.open(to[0], to[2])
    if (ground !== null && Math.abs(ground - p.at[1]) < 1) all.push([to[0], ground, to[2]])
  }
  return all.sort((a, b) => flat(p.at, a) - flat(p.at, b)).find(to => isFree(w, p.task.who, to, at) && host.way(p.at, to) !== null) ?? null
}

/** The place a few steps from someone where they stand best to reach `hand`: about `far` from it. Null when they stay. */
function standing(w: World, p: PersonState, hand: V3, far: number): V3 | null {
  const d = flat(p.at, hand)
  // Someone who is a little nearer or farther than they would be stays.
  if (d < far + 0.06 && d > far - 0.16) return null
  const from = headingTo(hand, p.at)
  let best: V3 | null = null
  let least = Math.max(d - far, 0) * 3
  for (const more of [0, 0.08, 0.16, 0.24]) for (let k = -6; k <= 6; k++) {
    const flatly = add(hand, scale(ahead(from + k * 15 * RADIANS), far + more))
    const to: V3 = [flatly[0], p.at[1], flatly[2]]
    const cost = more * 3 + flat(p.at, to) * 0.5
    if (cost < least && fits(w, p, to) && isFree(w, p.task.who, to, hand)) { best = to; least = cost }
  }
  return best
}

/** Goes to where a hand gets to `hand` from, and faces it. `from` is where the way there ends, and `far` how far from the
 * hand's place they stand then. */
function comeNear(w: World, p: PersonState, hand: V3, far: number, from: () => V3 | null, dt: number): "there" | "on" | "stuck" {
  const t = p.task
  const now = w.s.time
  if (t.step === 0) {
    if (flat(p.at, hand) > Math.max(ARM, far + 0.15) || !isFree(w, t.who, p.at, hand)) {
      if (!t.to && !(t.to = from())) return "stuck"
      const how = walk(w, p, t.to, 0.15, dt)
      if (how !== "there") return how
    }
    t.step = 1
    t.until = now + 2
    t.to = standing(w, p, hand, far)
  }
  const left = turn(p, headingTo(p.at, hand), dt)
  if (t.to && now < t.until && glide(p, t.to, dt) > 0.03) return "on"
  halt(p, dt)
  return left < 0.05 && Math.hypot(p.speed, p.side) < 0.05 ? "there" : "on"
}

/** The ground below the seat of a chair. */
const belowSeat = (w: World, p: PersonState, chair: ThingState): V3 => { const at = add(chair.at, turned(chair.turn, needSeat(w.files, chair.kind, w.kindOf(chair), chair.model))); return [at[0], p.at[1], at[2]] }
const frontOf = (w: World, p: PersonState, chair: ThingState): V3 => add(belowSeat(w, p, chair), scale(ahead(w.headingOfThing(chair)), CHAIR_FRONT))
/** From the place before a chair to where someone stands who sits down on it or gets up: beside the chair when something is in
 * the way before it. */
function besideChair(w: World, p: PersonState, chair: ThingState): V3 | null {
  const front = frontOf(w, p, chair)
  const past = w.number(chair)
  if (fits(w, p, front, past)) return null
  const heading = w.headingOfThing(chair)
  const far = w.map.sizeOf(chair.model)[0] / 2 + 0.25
  const sides = [far, -far].map(side => add(scale(ahead(heading), 0.1 - CHAIR_FRONT), scale(ahead(heading + Math.PI / 2), side)))
  return sides.find(off => { const to = add(front, off); return Math.abs((host.top([to[0], p.at[1] + 0.3, to[2]]) ?? Infinity) - p.at[1]) < 0.15 && fits(w, p, to, past) }) ?? null
}
/** The parts of sitting down and of getting up in which someone goes beside the chair. */
const ASIDE = { sit: [0, 0.7], rise: [0.25, 1] } as const
/** Moves someone on who sits down or gets up beside the chair. */
function goAside(w: World, p: PersonState, a: ActState, dt: number): void {
  if (!a.aside || (a.name !== "sit" && a.name !== "rise")) return
  const [from, to] = ASIDE[a.name]
  const done = (time: number): number => { const x = clamp(((time - a.begun) / a.seconds - from) / (to - from), 0, 1); return x * x * (3 - 2 * x) }
  p.at = add(p.at, scale(a.aside, (done(w.s.time) - done(w.s.time - dt)) * (a.name === "sit" ? -1 : 1)))
}

/** Lets someone get up from a chair or from the ground. */
function getUp(w: World, p: PersonState): void {
  if (bodyOf(w, p)) {
    // The pose changes by itself, and the next task begins when it is on its legs.
    startAct(w, p, "get_up", { seconds: p.posture === "lies" ? 1.2 : 0.5 })
    p.posture = "stands"
    return
  }
  const chair = p.posture === "sits" ? w.thing(p.seat ?? "") : null
  startAct(w, p, p.posture === "sits" ? "rise" : "get_up", { aside: chair && besideChair(w, p, chair) })
  if (p.posture === "lies") p.posture = "stands"
}

/** Goes on with what nothing interrupts: sitting down, getting up and falling. Says whether that is what they do. */
function isHeld(w: World, p: PersonState, dt: number): boolean {
  const a = p.act
  if (!a) return false
  goAside(w, p, a, dt)
  if (w.s.time < a.begun + a.seconds) {
    if (!WHOLE.has(a.name)) return false
    p.speed = p.side = p.spin = 0
    if (a.name === "fall" && a.to) {
      // Where they will get up.
      const to = add(p.at, scale(sub(a.to, p.at), 1 - Math.exp(-4 * dt)))
      const ground = host.open(to[0], to[2])
      if (ground !== null) p.at = [to[0], ground, to[2]]
    }
    return true
  }
  p.act = null
  if (a.name === "rise") {
    const at = add(p.at, scale(ahead(p.heading), CHAIR_FRONT))
    p.at = [at[0], p.at[1], at[2]]
    p.posture = "stands"
    p.seat = null
  }
  return false
}

/** Turns someone who stands to what they aim at. */
function faceAim(w: World, p: PersonState, dt: number): void {
  const to = facesAim(w, p)
  if (to !== null && p.posture === "stands") turn(p, to, dt)
}

/** What someone does without getting up first. */
const SEATED = new Set<TaskName>(["none", "wait", "act", "lookAt", "lookAround", "fall"])
/** What an animal does while it sits. */
const SITTING = new Set(["bark", "howl", "wag"])
const LYING = new Set<TaskName>(["none", "wait", "fall"])
/** Where someone alert looks: degrees from where they looked first, a second or so each. */
const GLANCES = [-50, 45, 0, -110, -70, 95, 60, 0]
const GLANCE = 1.05

/** Moves someone on with their task. */
export function moveOn(w: World, p: PersonState, dt: number): void {
  if (p.rides) { rideOn(w, p, dt); return }
  if (p.climbs && climbs(w, p, dt)) return
  const { heading } = p
  if (!isHeld(w, p, dt)) {
    if ((p.posture === "sits" && (!SEATED.has(p.task.name) || (p.task.name === "act" && bodyOf(w, p) && !SITTING.has(p.task.gesture!))) && !(p.task.name === "sit" && p.task.step > 1)) || (p.posture === "lies" && !LYING.has(p.task.name))) getUp(w, p)
    else work(w, p, dt)
  }
  pullUp(w, p)
  aimOn(w, p, dt)
  if (p.heading === heading) p.spin = 0
}

/** Takes someone who pulls up on an edge along the way of that movement, to the place on top that `to` is. */
function pullUp(w: World, p: PersonState): void {
  if (p.act?.name !== "pull_up" || !p.act.to) return
  const { up, ahead: on } = pullUpAt(w.s.time - p.act.begun)
  p.at = add(add(p.act.to, scale(ahead(p.heading), on)), [0, up, 0])
}

/** Lets those who aim look at it, and turn to it while they stay where they are. */
function aimOn(w: World, p: PersonState, dt: number): void {
  const at = p.stance && pointOf(w, p.stance)
  if (!at) return
  p.looks = at
  if (p.posture === "stands" && p.speed < 0.05 && ["none", "wait", "act"].includes(p.task.name)) turn(p, headingTo(p.at, at), dt)
}

/** The thing that a task needs in their hands, or nothing when they do not have it any more. */
function inHand(w: World, p: PersonState): ThingState | null { const x = w.thing(p.task.what!); return x && x.holder === p.name ? x : null }

function work(w: World, p: PersonState, dt: number): void {
  const t = p.task
  const now = w.s.time
  switch (t.name) {
    case "goTo": {
      const how = walk(w, p, t.to!, NEAR, dt)
      if (how === "there") finish(w, p)
      else if (how === "stuck") giveUp(w, p)
      return
    }
    case "follow": {
      const who = w.person(t.who!)
      if (!who) return giveUp(w, p)
      const d = flat(p.at, who.at)
      // They let someone go a step ahead before they set off again.
      p.looks = d < 5 ? add(w.eyes(who), [0, -0.05, 0]) : null
      if (d <= t.distance || (p.speed < 0.05 && d < t.distance + 0.5 && t.distance > 1)) { halt(p, dt); p.sneaks = t.sneak; turn(p, headingTo(p.at, who.at), dt); t.way = null; t.until = t.step = 0; return }
      // `until` is since when there is no way, and `step` whether that was told.
      const how = t.until && now - t.planned < 0.4 ? "stuck" : walk(w, p, who.at, t.distance * 0.9, dt)
      if (how !== "stuck") { t.until = t.step = 0; return }
      halt(p, dt)
      t.until ||= now
      if (t.step || now - t.until < GIVES_UP) return
      t.step = 1
      tellStuck(w, p, t)
      return
    }
    case "flee": {
      if (!t.to) {
        let best = -1
        for (let k = 0; k < 16; k++) {
          const at = add(t.from!, scale(ahead((k / 16) * 2 * Math.PI), t.distance))
          const ground = host.open(at[0], at[2])
          if (ground === null) continue
          const to: V3 = [at[0], ground, at[2]]
          const way = host.way(p.at, to)
          if (!way) continue
          let long = 0
          let from = p.at
          for (const c of way) { long += flat(from, c); from = c }
          const good = distance(to, t.from!) * 2 - long
          if (good > best) { best = good; t.to = to }
        }
        if (!t.to) return giveUp(w, p)
      }
      const how = walk(w, p, t.to, 0.4, dt)
      if (how === "there") finish(w, p)
      else if (how === "stuck") giveUp(w, p)
      return
    }
    case "patrol": {
      if (t.until > now) { halt(p, dt); turn(p, t.heading, dt); return }
      const spot = p.route.spots[t.step % p.route.spots.length]!
      const to = w.point(spot)
      const how = walk(w, p, to, NEAR, dt)
      if (how === "on") return
      if (how === "stuck") { w.tell(p, "stuck", { task: "patrol" }); if (p.task !== t) return }
      t.step = (t.step + 1) % p.route.spots.length
      t.way = null
      // While they wait they look back the way they came from, or around from the last spot.
      t.heading = wrapped(p.heading + (w.random() - 0.5) * 2.4)
      t.until = now + p.route.wait
      return
    }
    case "lookAt": {
      halt(p, dt)
      p.looks = t.from!
      const off = p.posture === "sits" ? 0 : turn(p, headingTo(p.at, t.from!), dt)
      if (off < 0.05 && now - t.begun > 0.6) finish(w, p)
      return
    }
    case "lookAround": {
      halt(p, dt)
      const n = Math.floor((now - t.begun) / GLANCE) % GLANCES.length
      p.looks = add(add(p.at, scale(ahead(t.heading + GLANCES[n]! * RADIANS), 6)), [0, (w.pointOn(p, 1.45)[1] - p.at[1]) * (1 + 0.17 * Math.sin(n * 2.4)), 0])
      // The body goes along when the neck does not get there.
      let body = 0
      for (const g of GLANCES.slice(0, n + 1)) if (Math.abs(g - body) > 55) body = g - Math.sign(g) * 25
      if (p.posture === "stands") turn(p, t.heading + body * RADIANS, dt)
      if (now >= t.until) finish(w, p)
      return
    }
    case "sit": {
      if (!t.who) { halt(p, dt); if (p.speed < 0.05) { p.posture = "sits"; p.speed = p.side = 0; if (now > t.begun + 0.8) finish(w, p) } return }
      const chair = w.thing(t.who!)
      if (!chair) return giveUp(w, p)
      if (t.step > 1) return finish(w, p)
      const heading = w.headingOfThing(chair)
      const front = add(frontOf(w, p, chair), t.from ?? [0, 0, 0])
      if (t.step === 0) {
        if (!t.to) {
          t.from = besideChair(w, p, chair)
          if (t.from) {
            // They come to that place from the side, so that they do not walk into the chair.
            const by = add(front, t.from)
            const out = add(by, scale(unit(sub(by, [chair.at[0], by[1], chair.at[2]])), 0.35))
            t.to = host.open(out[0], out[2]) !== null && fits(w, p, out) ? out : by
          } else t.to = w.map.before(t.who!, p.at) ?? beside(w, p, chair.at)
          if (!t.to) return giveUp(w, p)
          return
        }
        const how = flat(p.at, front) < (t.from ? 0.1 : 0.35) ? "there" : walk(w, p, t.to, 0.12, dt)
        if (how === "stuck") return giveUp(w, p)
        if (how === "on") return
        t.step = 1
        t.until = now + 4
      }
      const left = turn(p, heading, dt)
      // They go back to the chair once it is behind them.
      const d = left < 0.9 ? glide(p, front, dt) : (halt(p, dt), 1)
      if (now < t.until && (d > 0.03 || left > 0.03 || Math.hypot(p.speed, p.side) > 0.06)) return
      p.at = add(belowSeat(w, p, chair), t.from ?? [0, 0, 0])
      p.heading = heading
      p.speed = p.side = 0
      p.posture = "sits"
      p.seat = chair.name
      t.step = 2
      startAct(w, p, "sit", { aside: t.from })
      return
    }
    case "stand":
    case "getOut": return finish(w, p)
    case "fall": {
      if (t.step > 0) return finish(w, p)
      t.step = 1
      const push = t.from!
      p.posture = "lies"
      p.seat = null
      p.sneaks = false
      startAct(w, p, "fall", { to: add(p.at, scale(unit([push[0], 0, push[2]]), FALLS + Math.hypot(push[0], push[2]) * 0.12)) }).push = [...push]
      return
    }
    case "use":
    case "getIn":
    case "drive":
    case "pickUp": {
      const x = w.thing(t.who!) ?? w.person(t.who!)
      if (!x) return giveUp(w, p)
      const body = bodyOf(w, p)
      if (!p.act) {
        if (t.step > 1) return finish(w, p)
        const thing = "home" in x ? x : null
        if (thing && (thing.gone || (thing.holder && thing.holder !== p.name))) return giveUp(w, p)
        const takes = t.name === "pickUp" || (thing !== null && !!w.kindOf(thing).carry)
        const hand = !thing ? w.pointOn(x as PersonState, 1.15) : takes ? middleOf(w, thing) : handle(w, p, thing, body ? ANYBODY.eyes : 1.15)
        const half = thing && takes ? Math.min(...w.map.sizeOf(thing.model).filter((_, i) => i !== 1)) / 2 : 0
        const far = body ? mouthOff(body, hand[1] - p.at[1]) : standOff(w, p, hand, takes ? (isLarge(w, thing!) ? half + 0.05 : 0) : thing ? 0 : 0.25)
        const how = comeNear(w, p, hand, far, () => (takes ? beside(w, p, hand) : null) ?? w.map.before(t.who!, p.at) ?? beside(w, p, hand), dt)
        if (how === "stuck") return giveUp(w, p)
        if (how === "on") return
        t.step = 2
        startAct(w, p, takes ? "take" : "reach", { to: hand, thing: takes ? thing!.name : null })
        return
      }
      halt(p, dt)
      if (!touches(w, p)) return
      if (t.name === "use") return w.use(p, t.who!)
      if (t.name === "getIn" || t.name === "drive") { if (!getIn(w, p, x as ThingState, t.name === "drive" ? 0 : undefined)) giveUp(w, p); return }
      const thing = x as ThingState
      // It may have gone from there meanwhile.
      if (thing.gone || (thing.holder && thing.holder !== p.name) || distance(middleOf(w, thing), p.act.to!) > 0.35) { p.act = null; return giveUp(w, p) }
      w.take(p, thing)
      return
    }
    case "putDown": {
      if (!p.act) {
        if (t.step > 1) return finish(w, p)
        const thing = inHand(w, p)
        if (!thing) return giveUp(w, p)
        const size = w.map.sizeOf(thing.model)
        const hand = add(t.place!.at, [0, size[1] / 2, 0])
        const body = bodyOf(w, p)
        const how = comeNear(w, p, hand, body ? mouthOff(body, hand[1] - p.at[1]) : standOff(w, p, hand, isLarge(w, thing) ? Math.min(size[0], size[2]) / 2 + 0.05 : 0), () => beside(w, p, t.place!.at), dt)
        if (how === "stuck") return giveUp(w, p)
        if (how === "on") return
        t.step = 2
        startAct(w, p, "put", { to: hand, thing: thing.name })
        return
      }
      halt(p, dt)
      if (!touches(w, p)) return
      const thing = inHand(w, p)
      if (!thing) return
      w.letGo(thing)
      w.place(thing, t.place!.at, t.place!.turn)
      return
    }
    case "handOver": {
      const who = w.person(t.who!)
      if (!who) return giveUp(w, p)
      if (!p.act) {
        if (t.step > 1) return finish(w, p)
        const thing = inHand(w, p)
        if (!thing) return giveUp(w, p)
        const d = flat(p.at, who.at)
        if (d > BETWEEN + 0.15) { if (walk(w, p, who.at, BETWEEN, dt) === "stuck") giveUp(w, p); return }
        t.way = null
        halt(p, dt)
        p.looks = w.eyes(who)
        // Someone with nothing to do turns to them first.
        const waits = who !== w.s.player && who.task.name === "none" && who.posture === "stands" && !who.act && Math.abs(wrapped(headingTo(who.at, p.at) - who.heading)) > 0.3
        if (turn(p, headingTo(p.at, who.at), dt) > 0.05 || p.speed > 0.05 || waits) return
        t.step = 2
        const to = between(w, p, who)
        startAct(w, p, "give", { to, thing: thing.name })
        // The other one reaches out, too, when they face each other.
        if (!who.act && who.posture === "stands" && Math.abs(wrapped(headingTo(who.at, p.at) - who.heading)) < 0.8) startAct(w, who, "take", { to, thing: thing.name, seconds: p.act!.seconds, touch: p.act!.touch })
        return
      }
      halt(p, dt)
      if (!touches(w, p)) return
      const thing = inHand(w, p)
      if (thing) w.take(who, thing)
      return
    }
    case "throw": {
      halt(p, dt)
      const thing = inHand(w, p)
      if (!p.act) {
        if (t.step > 1) return finish(w, p)
        if (!thing) return giveUp(w, p)
        if (turn(p, headingTo(p.at, t.to!), dt) > 0.05 || p.speed > 0.05) return
        t.step = 2
        startAct(w, p, "throw", { to: t.to, thing: thing.name })
        return
      }
      if (!touches(w, p) || !thing) return
      const from = add(add(w.pointOn(p, 1.65), scale(ahead(p.heading), 0.4)), scale(ahead(p.heading + Math.PI / 2), 0.18))
      const seconds = clamp(distance(from, t.to!) / 9, 0.3, 1.4)
      w.letGo(thing)
      w.place(thing, from, byHeading(p.heading))
      host.push(w.number(thing), add(scale(sub(t.to!, from), 1 / seconds), [0, 4.905 * seconds, 0]))
      return
    }
    case "knock": {
      const x = w.thing(t.who!)
      if (!x) return giveUp(w, p)
      if (!p.act) {
        if (t.step > 1) return finish(w, p)
        const hand = handle(w, p, x, 1.5, true)
        const how = comeNear(w, p, hand, KNOCKS_FROM, () => w.map.before(t.who!, p.at) ?? beside(w, p, x.at), dt)
        if (how === "stuck") return giveUp(w, p)
        if (how === "on") return
        t.step = 2
        startAct(w, p, "knock", { to: hand })
        return
      }
      halt(p, dt)
      const since = now - p.act.begun
      if (KNOCKS.some(at => since >= at && since - dt < at)) w.emit("knock", p.act.to!, {}, p.name)
      return
    }
    case "act": {
      halt(p, dt)
      if (p.act) return
      if (t.step > 0) return finish(w, p)
      const to = t.who ? w.point(t.who) : t.to
      if (to && p.posture === "stands" && flat(p.at, to) > 0.3) {
        const way = headingTo(p.at, to)
        if (Math.abs(wrapped(way - p.heading)) > 0.45) t.held = 1
        if (t.held && turn(p, way, dt) > 0.05) return
      }
      t.step = 1
      const body = bodyOf(w, p)
      startAct(w, p, t.gesture!, { to: t.to, about: t.who, seconds: t.distance || (body ? actOf(body, t.gesture!) : secondsOf(w, t.gesture!)), cloth: t.cloth })
      if (body && CALLS.has(t.gesture!)) w.emit(t.gesture!, w.eyes(p), {}, p.name)
      return
    }
    case "wait":
      halt(p, dt)
      faceAim(w, p, dt)
      if (now >= t.until) finish(w, p)
      return
    case "none": {
      halt(p, dt)
      const giver = w.s.people.find(o => o.task.name === "handOver" && o.task.who === p.name && flat(o.at, p.at) < BETWEEN + 0.3)
      if (giver && !p.act && p.posture === "stands") turn(p, headingTo(p.at, giver.at), dt)
      else faceAim(w, p, dt)
    }
  }
}
