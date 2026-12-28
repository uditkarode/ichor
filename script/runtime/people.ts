/** How characters carry out their tasks: ways over the ground, turns, and what they do at the end of them. */
import { host } from "./host.js"
import type { Q4, V3 } from "./host.js"
import { CHAIR_FRONT, GESTURES, handle, isLarge, KNOCKS, middleOf, standOff, startAct, touches, WHOLE } from "./moves.js"
import type { PersonState, ThingState, World } from "./world.js"
import { add, ahead, byHeading, clamp, distance, dot, flat, headingTo, RADIANS, scale, sub, unit, wrapped } from "./vec.js"

export type TaskName = "goTo" | "follow" | "flee" | "patrol" | "lookAt" | "lookAround" | "sit" | "stand" | "fall" | "use" | "pickUp" | "putDown" | "handOver" | "throw" | "knock" | "act" | "wait" | "none"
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
  /** The corners that are left, and when they were worked out. */
  way: V3[] | null
  planned: number
  /** Seconds without getting on. */
  held: number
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
/** Meters a second of the last small steps to a place. */
const SMALL_STEPS = 0.7
/** From the feet of someone who stands to their hips when they lie, for a fall without a push. */
const FALLS = 0.5

/** Turns someone towards a heading. Returns how much is left. */
function turn(p: PersonState, to: number, dt: number): number {
  const off = wrapped(to - p.heading)
  // As fast as they can still stop at the end of it.
  const want = Math.sign(off) * Math.min(SPIN, Math.sqrt(2 * SPIN_UP * 0.7 * Math.abs(off)))
  p.spin += clamp(want - p.spin, -SPIN_UP * dt, SPIN_UP * dt)
  if (Math.abs(off) <= Math.max(Math.abs(p.spin) * dt, 0.002)) { p.heading = wrapped(to); p.spin = 0; return 0 }
  p.heading = wrapped(p.heading + p.spin * dt)
  return Math.abs(wrapped(to - p.heading))
}

function halt(p: PersonState, dt: number): void {
  const v = Math.hypot(p.speed, p.side)
  const left = v > 0 ? Math.max(v - STOPS * dt, 0) / v : 0
  p.speed *= left
  p.side *= left
}

/** Small steps to a place near by, in any direction. Returns how far it is, or 0 when they can't get nearer. */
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

/** Goes on along a way to `to`. Returns "there", "on" or "stuck". */
function walk(w: World, p: PersonState, to: V3, near: number, dt: number): "there" | "on" | "stuck" {
  const t = p.task
  const now = w.s.time
  const def = w.characterOf(p)
  if (flat(p.at, to) <= near) { t.way = null; return "there" }
  const last = t.way?.at(-1)
  // A goal that moves needs a new way now and then, and so does someone who does not get on.
  if (!t.way || (last && flat(last, to) > 0.5 && now - t.planned > 0.4) || t.held > 0.8) {
    if (t.held > 0.8) t.held = 0
    t.way = host.way(p.at, to)
    t.planned = now
    if (!t.way) return "stuck"
  }
  while (t.way.length > 1 && flat(p.at, t.way[0]!) < 0.3) t.way.shift()
  const next = t.way[0]
  if (!next || (t.way.length === 1 && flat(p.at, next) < Math.max(near, 0.1))) { t.way = null; return "there" }
  let left = 0
  let from = p.at
  for (const c of t.way) { left += flat(from, c); from = c }
  // Others are walked around on the side where they are not.
  let way = headingTo(p.at, next)
  let slow = 1
  for (const o of [w.s.player, ...w.s.people]) {
    if (o === p || o.name === t.who) continue
    const d = flat(p.at, o.at)
    const off = wrapped(headingTo(p.at, o.at) - way)
    if (d > 1.4 || Math.abs(off) > 1.2) continue
    way -= (off >= 0 ? 1 : -1) * 0.9 * (1 - d / 1.4)
    if (d < APART) slow = 0.35
  }
  p.side = 0
  const off = turn(p, way, dt)
  p.sneaks = t.sneak
  // Whoever has to turn far does that first, on the spot.
  const pace = (t.sneak ? def.sneak ?? 0.9 : t.run ? def.run ?? 3.6 : def.walk ?? 1.3) * clamp((1.25 - off) / 0.7, 0, 1) * slow
  const up = t.run ? RUN_UP : WALK_UP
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

function finish(w: World, p: PersonState): void {
  const name = p.task.name
  p.task = resting(w.s.time)
  p.sneaks = false
  w.tell(p, "done", { task: name })
}
function giveUp(w: World, p: PersonState): void {
  const name = p.task.name
  p.task = resting(w.s.time)
  p.sneaks = false
  w.tell(p, "stuck", { task: name })
}

/** Open ground beside a point, the nearest to where someone is that they can get to. */
function beside(p: PersonState, at: V3): V3 | null {
  const all: V3[] = []
  for (const far of [0.45, 0.65, 0.85, 1.05]) for (let k = 0; k < 12; k++) {
    const to = add(at, scale(ahead((k / 6) * Math.PI), far))
    const ground = host.open(to[0], to[2])
    if (ground !== null && Math.abs(ground - p.at[1]) < 1) all.push([to[0], ground, to[2]])
  }
  return all.sort((a, b) => flat(p.at, a) - flat(p.at, b)).find(to => host.way(p.at, to) !== null) ?? null
}

/** Goes to where a hand gets to `hand` from, and faces it. `from` is where the way there ends, and `far` how far from the
 * hand's place they stand then. */
function comeNear(w: World, p: PersonState, hand: V3, far: number, from: () => V3 | null, dt: number): "there" | "on" | "stuck" {
  const t = p.task
  const now = w.s.time
  if (t.step === 0) {
    const d = flat(p.at, hand)
    const chest = add(p.at, [0, 1.1, 0])
    const near = d < Math.max(ARM, far + 0.15) && (host.ray(chest, [hand[0], chest[1], hand[2]], t.who ? w.numberOf(t.who) : -1)?.share ?? 1) > 0.7
    if (!near) {
      if (!t.to && !(t.to = from())) return "stuck"
      const how = walk(w, p, t.to, 0.15, dt)
      if (how !== "there") return how
    }
    t.step = 1
    t.until = now + 1.6
  }
  const left = turn(p, headingTo(p.at, hand), dt)
  const back = unit([p.at[0] - hand[0], 0, p.at[2] - hand[2]])
  const d = flat(p.at, hand)
  const to = add(p.at, scale(back, far - d))
  // Someone who is a little nearer or farther than they would be stays.
  const steps = d > far + 0.06 || d < far - 0.16
  if (steps && now < t.until && host.open(to[0], to[2]) !== null) { glide(p, to, dt); return "on" }
  halt(p, dt)
  return left < 0.05 && Math.hypot(p.speed, p.side) < 0.05 ? "there" : "on"
}

/** Lets someone get up from a chair or from the ground. */
function getUp(w: World, p: PersonState): void { startAct(w, p, p.posture === "sits" ? "rise" : "get_up"); if (p.posture === "lies") p.posture = "stands" }

/** Goes on with what nothing interrupts: sitting down, getting up and falling. Says whether that is what they do. */
function isHeld(w: World, p: PersonState, dt: number): boolean {
  const a = p.act
  if (!a) return false
  if (w.s.time < a.begun + a.seconds) {
    if (!WHOLE.has(a.name)) return false
    p.speed = p.side = p.spin = 0
    if (a.name === "fall" && a.to) {
      // Where the hips will lie.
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

/** What someone does without getting up first. */
const SEATED = new Set<TaskName>(["none", "wait", "act", "lookAt", "lookAround", "fall"])
const LYING = new Set<TaskName>(["none", "wait", "fall"])
/** Where someone alert looks: degrees from where they looked first, a second or so each. */
const GLANCES = [-50, 45, 0, -110, -70, 95, 60, 0]
const GLANCE = 1.05

/** Moves someone on with their task. */
export function moveOn(w: World, p: PersonState, dt: number): void {
  const { heading } = p
  if (!isHeld(w, p, dt)) {
    if ((p.posture === "sits" && !SEATED.has(p.task.name) && !(p.task.name === "sit" && p.task.step > 1)) || (p.posture === "lies" && !LYING.has(p.task.name))) getUp(w, p)
    else work(w, p, dt)
  }
  if (p.heading === heading) p.spin = 0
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
      if (d <= t.distance || (p.speed < 0.05 && d < t.distance + 0.5 && t.distance > 1)) { halt(p, dt); p.sneaks = t.sneak; turn(p, headingTo(p.at, who.at), dt); t.way = null; return }
      if (walk(w, p, who.at, t.distance * 0.9, dt) === "stuck") { halt(p, dt); t.planned = now; if ((t.held += dt) > 2) giveUp(w, p) }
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
      p.looks = add(add(p.at, scale(ahead(t.heading + GLANCES[n]! * RADIANS), 6)), [0, 1.45 + 0.25 * Math.sin(n * 2.4), 0])
      // The body goes along when the neck does not get there.
      let body = 0
      for (const g of GLANCES.slice(0, n + 1)) if (Math.abs(g - body) > 55) body = g - Math.sign(g) * 25
      if (p.posture === "stands") turn(p, t.heading + body * RADIANS, dt)
      if (now >= t.until) finish(w, p)
      return
    }
    case "sit": {
      const chair = w.thing(t.who!)
      if (!chair) return giveUp(w, p)
      if (t.step > 1) return finish(w, p)
      const heading = w.headingOfThing(chair)
      const front = add([chair.at[0], p.at[1], chair.at[2]], scale(ahead(heading), CHAIR_FRONT))
      if (t.step === 0) {
        if (!t.to && !(t.to = w.map.before(t.who!, p.at) ?? beside(p, chair.at))) return giveUp(w, p)
        const how = flat(p.at, front) < 0.35 ? "there" : walk(w, p, t.to, 0.12, dt)
        if (how === "stuck") return giveUp(w, p)
        if (how === "on") return
        t.step = 1
        t.until = now + 4
      }
      const left = turn(p, heading, dt)
      // They go back to the chair once it is behind them.
      const d = left < 0.9 ? glide(p, front, dt) : (halt(p, dt), 1)
      if (now < t.until && (d > 0.03 || left > 0.03 || Math.hypot(p.speed, p.side) > 0.12)) return
      p.at = [chair.at[0], p.at[1], chair.at[2]]
      p.heading = heading
      p.speed = p.side = 0
      p.posture = "sits"
      p.seat = chair.name
      t.step = 2
      startAct(w, p, "sit")
      return
    }
    case "stand": return finish(w, p)
    case "fall": {
      if (t.step > 0) return finish(w, p)
      t.step = 1
      const push = t.from!
      p.posture = "lies"
      p.seat = null
      p.sneaks = false
      startAct(w, p, "fall", { to: add(p.at, scale(unit([push[0], 0, push[2]]), FALLS + Math.hypot(push[0], push[2]) * 0.12)) })
      return
    }
    case "use":
    case "pickUp": {
      const x = w.thing(t.who!) ?? w.person(t.who!)
      if (!x) return giveUp(w, p)
      if (!p.act) {
        if (t.step > 1) return finish(w, p)
        const thing = "home" in x ? x : null
        if (thing && (thing.gone || (thing.holder && thing.holder !== p.name))) return giveUp(w, p)
        const takes = t.name === "pickUp" || (thing !== null && !!w.kindOf(thing).carry)
        const hand = !thing ? add(x.at, [0, 1.15, 0]) : takes ? middleOf(w, thing) : handle(w, p, thing, 1.15)
        const half = thing && takes ? Math.min(...w.map.sizeOf(thing.model).filter((_, i) => i !== 1)) / 2 : 0
        const how = comeNear(w, p, hand, standOff(hand[1] - p.at[1], takes ? (isLarge(w, thing!) ? half + 0.05 : 0) : thing ? 0 : 0.25), () => w.map.before(t.who!, p.at) ?? beside(p, x.at), dt)
        if (how === "stuck") return giveUp(w, p)
        if (how === "on") return
        t.step = 2
        startAct(w, p, takes ? "take" : "reach", { to: hand, thing: takes ? thing!.name : null })
        return
      }
      halt(p, dt)
      if (!touches(w, p)) return
      if (t.name === "use") return w.use(p, t.who!)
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
        const how = comeNear(w, p, hand, standOff(hand[1] - p.at[1], isLarge(w, thing) ? Math.min(size[0], size[2]) / 2 + 0.05 : 0), () => beside(p, t.place!.at), dt)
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
        if (turn(p, headingTo(p.at, who.at), dt) > 0.05 || p.speed > 0.05) return
        t.step = 2
        const to: V3 = [(p.at[0] + who.at[0]) / 2, p.at[1] + 1.12, (p.at[2] + who.at[2]) / 2]
        startAct(w, p, "give", { to, thing: thing.name })
        // The other one reaches out, too, when they face each other.
        if (!who.act && who.posture === "stands" && Math.abs(wrapped(headingTo(who.at, p.at) - who.heading)) < 0.8) startAct(w, who, "take", { to, thing: thing.name, seconds: p.act!.seconds })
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
      const from = add(add(p.at, scale(ahead(p.heading), 0.4)), add(scale(ahead(p.heading + Math.PI / 2), 0.18), [0, 1.65, 0]))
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
        const hand = handle(w, p, x, 1.5, false)
        const how = comeNear(w, p, hand, KNOCKS_FROM, () => w.map.before(t.who!, p.at) ?? beside(p, x.at), dt)
        if (how === "stuck") return giveUp(w, p)
        if (how === "on") return
        t.step = 2
        startAct(w, p, "knock", { to: hand })
        return
      }
      halt(p, dt)
      const since = now - p.act.begun
      if (KNOCKS.some(at => since >= at && since - dt < at)) w.emit("knock", p.act.to!, 1, p.name)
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
      startAct(w, p, t.gesture!, { to: t.to, about: t.who, seconds: t.distance || GESTURES[t.gesture!]! })
      return
    }
    case "wait":
      halt(p, dt)
      if (now >= t.until) finish(w, p)
      return
    case "none":
      halt(p, dt)
  }
}
