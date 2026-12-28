/** How characters carry out their tasks: ways over the ground, turns, and what they do at the end of them. */
import { DOING, host } from "./host.js"
import type { V3 } from "./host.js"
import type { PersonState, World } from "./world.js"
import { short } from "./story.js"
import { add, ahead, clamp, distance, flat, headingTo, RADIANS, scale, wrapped } from "./vec.js"

export interface TaskState {
  name: "goTo" | "follow" | "flee" | "patrol" | "lookAt" | "lookAround" | "sit" | "use" | "wait" | "none"
  begun: number
  run: boolean
  /** Where a way goes to, whom or what it is about, and how near is near enough. */
  to: V3 | null
  who: string | null
  from: V3 | null
  distance: number
  until: number
  heading: number
  /** Which spot of a patrol is next. */
  step: number
  /** The corners that are left, and when they were worked out. */
  way: V3[] | null
  planned: number
  /** Seconds without getting on. */
  held: number
}
export const resting = (time: number): TaskState => ({ name: "none", begun: time, run: false, to: null, who: null, from: null, distance: 0, until: 0, heading: 0, step: 0, way: null, planned: -1, held: 0 })

const SPIN = 240 * RADIANS
const SPEED_UP = 5
const NEAR = 0.2
/** Where something is used from, and how far apart people keep. */
const ARM = 0.9
const APART = 0.65

/** Turns someone towards a heading. Returns how much is left. */
function turn(p: PersonState, to: number, dt: number): number {
  const off = wrapped(to - p.heading)
  p.heading = wrapped(p.heading + clamp(off, -SPIN * dt, SPIN * dt))
  return Math.abs(wrapped(to - p.heading))
}

function halt(p: PersonState, dt: number): void { p.speed = Math.max(p.speed - SPEED_UP * 1.6 * dt, 0) }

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
  const off = turn(p, way, dt)
  const pace = (t.run ? def.run ?? 3.6 : def.walk ?? 1.3) * clamp(1.4 - off, 0.05, 1) * slow
  const most = Math.min(pace, Math.sqrt(2 * SPEED_UP * Math.max(left - near, 0)) + 0.2)
  p.speed += clamp(most - p.speed, -SPEED_UP * 1.6 * dt, SPEED_UP * dt)
  const at = add(p.at, scale(ahead(p.heading), p.speed * dt))
  const ground = host.open(at[0], at[2])
  if (ground === null) {
    // Off the open ground, as beside a corner: straight to the next corner of the way.
    const straight = add(p.at, scale(ahead(headingTo(p.at, next)), Math.min(p.speed * dt, 0.03)))
    p.at = [straight[0], host.open(straight[0], straight[2]) ?? p.at[1], straight[2]]
    t.held += dt * 2
    return "on"
  }
  t.held = flat(at, p.at) < p.speed * dt * 0.5 || slow < 1 ? t.held + dt : Math.max(t.held - dt, 0)
  w.tread(p, flat(p.at, at), t.run ? 3 : 1)
  p.at = [at[0], ground, at[2]]
  return "on"
}

function finish(w: World, p: PersonState): void {
  const name = p.task.name
  p.task = resting(w.s.time)
  w.tell(p, "done", { task: name })
}
function giveUp(w: World, p: PersonState): void {
  const name = p.task.name
  p.task = resting(w.s.time)
  w.story.add(w.s.time, `${p.name} is stuck`, `${p.name} is stuck at ${short(p.at)}, in the task ${name}`)
  w.tell(p, "stuck", { task: name })
}

/** Moves someone on with their task. */
export function moveOn(w: World, p: PersonState, dt: number): void {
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
      if (d <= t.distance || (p.speed < 0.05 && d < t.distance + 0.5 && t.distance > 1)) { halt(p, dt); turn(p, headingTo(p.at, who.at), dt); t.way = null; return }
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
      p.looks = add(t.from!, [0, 0, 0])
      if (turn(p, headingTo(p.at, t.from!), dt) < 0.05) finish(w, p)
      return
    }
    case "lookAround": {
      halt(p, dt)
      const since = now - t.begun
      turn(p, t.heading + Math.sin(since * 1.5) * 1.3, dt * 0.5)
      if (now >= t.until) finish(w, p)
      return
    }
    case "sit":
    case "use": {
      const x = w.thing(t.who!) ?? w.person(t.who!)
      if (!x) return giveUp(w, p)
      if (p.doing === DOING.sit) return
      const from = t.to ?? (t.to = w.map.before(t.who!, p.at) ?? x.at)
      const how = flat(p.at, x.at) < ARM ? "there" : walk(w, p, from, t.name === "sit" ? 0.15 : 0.25, dt)
      if (how === "stuck") return giveUp(w, p)
      if (how === "on") return
      halt(p, dt)
      if (t.name === "sit") {
        const chair = w.thing(t.who!)!
        p.at = [chair.at[0], p.at[1], chair.at[2]]
        p.heading = w.headingOfThing(chair)
        p.speed = 0
        p.doing = DOING.sit
        return
      }
      if (turn(p, headingTo(p.at, x.at), dt) > 0.1) return
      p.doing = DOING.reach
      w.use(p, t.who!)
      if (p.task === t) finish(w, p)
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
