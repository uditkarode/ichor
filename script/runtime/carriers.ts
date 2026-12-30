/** Things that go along a way by themselves, such as a train or a ferry, and people whom things that move carry or push. */
import { host } from "./host.js"
import type { Q4, V3 } from "./host.js"
import { Refusal } from "./refusal.js"
import { add, byHeading, byTilt, flat, headingOf, headingTo, scale, size, sub, times, turned, wrapped } from "./vec.js"
import type { PersonState, ThingState, World } from "./world.js"

/** What `travel` of a kind returns. */
export interface Travel { speed: number; then?: "back" | "round" | "stop"; wait?: number; turns?: boolean; speeds_up?: number }
/** Where something is on its way. */
export interface TrackState {
  /** The points that it goes through. The first one is where the place put it. */
  points: V3[]
  /** Meters from the first point, and the speed there. */
  gone: number
  speed: number
  /** Whether it goes to the first point again, and how often it went all the way round. */
  back: boolean
  rounds: number
  /** The point that it goes to, and when it goes on after a wait. */
  next: number
  until: number
  /** How it was turned at first. */
  turn: Q4
}

/** Meters a second for each second that something with a way speeds up and brakes, when its kind does not say. */
const SPEEDS_UP = 1.2
/** Seconds that something stands still after it pressed someone against something. */
const GIVES_WAY = 0.7
/** Ticks of its way that it goes back then. */
const BACK = 4

const conjugate = (q: Q4): Q4 => [-q[0], -q[1], -q[2], q[3]]

/** Meters from the first point to each one, and to the first one again when it goes round. */
function marks(points: readonly V3[], round: boolean): number[] {
  const out = [0]
  for (let i = 1; i < points.length + (round ? 1 : 0); i++) out.push(out[i - 1]! + size(sub(points[i % points.length]!, points[i - 1]!)))
  return out
}
/** The point that is so many meters along. Before the first and after the last one it goes straight on. */
function along(points: readonly V3[], at: readonly number[], meters: number, round: boolean): V3 {
  const all = at.at(-1)!
  const d = round ? ((meters % all) + all) % all : meters
  let i = 1
  while (i < at.length - 1 && d > at[i]!) i++
  const a = points[i - 1]!, b = points[i % points.length]!, long = at[i]! - at[i - 1]!
  return add(a, scale(sub(b, a), long > 0 ? (d - at[i - 1]!) / long : 0))
}

/** The state of the way of a thing that a place gave one. */
export function trackOf(w: World, t: ThingState, way: readonly unknown[]): TrackState {
  if (way.length < 1) throw new Refusal(`the way of ${t.name} has no points`, { at: `places/${w.s.place}`, example: `${t.name}: put("${t.kind}", { at: [0, 0, 0], way: [[0, 0, -10], [8, 0, -10]] })` })
  return { points: [[...t.home.at], ...way.map(p => [...w.point(p)] as V3)], gone: 0, speed: 0, back: false, rounds: 0, next: 1, until: 0, turn: [...t.home.turn] }
}

/** Moves a thing on along its way. Returns whether it went anywhere. */
export function goOn(w: World, t: ThingState, how: Travel, dt: number): boolean {
  const k = t.track!, now = w.s.time
  const round = how.then === "round" && k.points.length > 2
  const at = marks(k.points, round), last = at.length - 1, wait = how.wait ?? 0
  const before = k.gone
  if (now >= k.until && !(how.then === "stop" && k.next > last)) {
    const up = how.speeds_up ?? SPEEDS_UP
    const left = Math.abs(at[Math.min(k.next, last)]! - k.gone)
    // It stands at each point when it waits there, and where it turns back.
    const stands = wait > 0 || (!round && (k.next >= last || (k.back && k.next === 0)))
    const most = Math.max(how.speed, 0)
    const want = Math.min(most, stands ? Math.sqrt(2 * up * left) + 0.02 : most)
    k.speed = want < k.speed ? Math.max(want, k.speed - up * 1.5 * dt) : Math.min(want, k.speed + up * dt)
    let step = Math.min(k.speed * dt, left)
    if (stands && left < 0.003 && most > 0) step = left
    k.gone += k.back ? -step : step
    if (most > 0 && Math.abs(at[Math.min(k.next, last)]! - k.gone) < 1e-6) {
      const point = round && k.next === last ? 0 : k.next
      if (stands) { k.speed = 0; k.until = now + wait }
      if (round) { k.next = k.next % last + 1; if (point === 0) { k.gone = 0; k.rounds++ } }
      else if (how.then === "stop") k.next++
      else { if (k.next === last) k.back = true; else if (k.next === 0) k.back = false; k.next += k.back ? -1 : 1 }
      w.tell(t, "arrive", { point })
    }
  } else k.speed = 0
  if (k.gone === before && w.s.tick) return false
  t.home = homeAt(w, t, k, how)
  return true
}

/** Where a thing belongs that is so far along its way. */
function homeAt(w: World, t: ThingState, k: TrackState, how: Travel): ThingState["home"] {
  const round = how.then === "round" && k.points.length > 2, at = marks(k.points, round)
  if (!how.turns) return { at: along(k.points, at, k.gone, round), turn: k.turn }
  // Both ends of it are on the way.
  const half = Math.max(w.map.sizeOf(t.model)[2] / 2 * 0.8, 0.1)
  // It begins as the place put it, straight along the first part of its way.
  const front = along(k.points, at, k.gone + half, round), rear = along(k.points, at, k.gone - half, round && (k.rounds > 0 || k.gone > half))
  const far = flat(rear, front)
  return { at: scale(add(front, rear), 0.5), turn: far < 1e-4 ? k.turn : times(byHeading(headingTo(rear, front)), byTilt(Math.atan2(front[1] - rear[1], far))) }
}

/** After a change of the files: a thing goes on from where it was on its way, when that has the same points as before. */
export function resume(w: World, t: ThingState, way: readonly unknown[], how: Travel): void {
  const was = t.track!, fresh = trackOf(w, t, way)
  if (JSON.stringify(was.points) !== JSON.stringify(fresh.points)) { t.track = null; return }
  t.home = homeAt(w, t, was, how)
}

/** Stops something for a moment and takes it back a little, because it presses someone against something. */
export function giveWay(w: World, t: ThingState): void {
  if (w.s.time < t.held) return
  t.held = w.s.time + GIVES_WAY
  t.pose.begun += BACK * w.s.dt
  if (!t.track) return
  const how = w.travelOf(t)
  t.track.gone = Math.max(t.track.gone + (t.track.back ? 1 : -1) * t.track.speed * BACK * w.s.dt, 0)
  t.track.speed = 0
  if (how) t.home = homeAt(w, t, t.track, how)
}

/** Who stands on a thing, among the characters. The player's body knows that by itself. */
export function ridersOf(w: World, t: ThingState): PersonState[] {
  const [wide, tall, deep] = w.map.sizeOf(t.model), reach = Math.hypot(wide, deep) / 2 + 0.3, n = w.number(t)
  return w.s.people.filter(p => flat(p.at, t.at) < reach && p.at[1] > t.at[1] - 0.4 && p.at[1] < t.at[1] + tall + 0.4 && host.ray(add(p.at, [0, 0.5, 0]), add(p.at, [0, -0.3, 0]))?.thing === n)
}

/** Takes characters along with a thing that went from one place to where it is now, and pushes those whom it runs into. */
export function takeAlong(w: World, t: ThingState, was: { at: V3; turn: Q4 }, riders: readonly PersonState[]): void {
  const more = times(t.turn, conjugate(was.turn))
  const to = (at: V3): V3 => add(t.at, turned(more, sub(at, was.at)))
  const spin = headingOf(more)
  for (const p of riders) {
    p.at = to(p.at)
    p.heading = wrapped(p.heading + spin)
    if (p.task.way) p.task.way = null
  }
  const [wide, tall, deep] = w.map.sizeOf(t.model), reach = Math.hypot(wide, deep) / 2 + 0.3, n = w.number(t)
  for (const p of w.s.people) {
    // From above their ankles to just below the top of the head.
    const { height } = w.built(p), from = height / 9, to_top = height * 17 / 18
    if (riders.includes(p) || flat(p.at, t.at) > reach || p.at[1] > t.at[1] + tall - 0.1 || p.at[1] + to_top < t.at[1]) continue
    const body = (at: V3): number[] => host.overlaps({ at: [at[0], at[1] + (from + to_top) / 2, at[2]], half: [0.2, (to_top - from) / 2, 0.2], turn: p.heading })
    if (!body(p.at).includes(n)) continue
    const way = sub(to(p.at), p.at), far = size(way)
    if (far < 1e-6) continue
    const there = add(p.at, scale(way, Math.min((far + 0.01) / far, 3)))
    if (body(there).includes(-1)) { w.press(t, p); continue }
    p.at = [there[0], p.at[1], there[2]]
    if (p.task.way) p.task.way = null
  }
}
