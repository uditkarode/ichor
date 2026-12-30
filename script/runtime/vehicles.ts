/** Cars, vans and mopeds: getting in and out, what the driver does, those who are hit, and the sounds and the lamps. pkg/motion/drive.blood
 * has the wheels, the springs and the tires. */
import type { KindDef } from "./defs.js"
import { DOING, host } from "./host.js"
import type { V3 } from "./host.js"
import { unlit } from "./handover.js"
import type { ModelMade } from "./handover.js"
import { finish, giveUp, resting } from "./people.js"
import type { TaskName } from "./people.js"
import { Refusal } from "./refusal.js"
import type { PersonState, ThingState, World, Input } from "./world.js"
import { add, ahead, clamp, dot, flat, headingOf, headingTo, RADIANS, scale, size, sub, turned, wrapped } from "./vec.js"

/** What a kind says about how it drives. */
export interface Drives {
  speed?: number
  speeds_up?: number
  steers?: number
  grip?: number
  seats?: readonly V3[]
  wheels?: readonly { at: V3; radius: number }[]
}
/** Who rides in what. */
export interface RideState {
  in: string
  /** 0 is that of the driver. */
  seat: number
  begun: number
  /** Whether they get out as soon as it stands. */
  leaves: boolean
  /** The heading of the vehicle and the view of the player at the end of the last tick, and the seconds since a hand moved the view. */
  went: number
  view: number
  still: number
}
/** Where someone drives along, for a character and for a bot. */
export interface Route {
  points: V3[]
  next: number
  round: boolean
  speed: number
  /** How near to the last point is near enough. */
  near: number
  /** Seconds that they did not get on, until when they go back, and how often they did. */
  held: number
  back: number
  tries: number
}

interface Facts { wheels: { at: V3; radius: number; wide: number; steers: boolean }[]; seats: V3[]; lamps: object[]; speed: number; speeds_up: number; steers: number; grip: number; stance: "drive" | "ride"; single: boolean }
interface Known { wheels: [front: number, back: number, side: number, radius: number]; seats: V3[]; front: V3; rear: V3; stance?: "ride"; single?: boolean; speed?: number }

/** The wheels, the seats and the places of the lamps on the right, for models of the library. */
const KNOWN: Record<string, Known> = {
  car_dark: { wheels: [-1.158, 1.339, 0.76, 0.297], seats: [[-0.36, 0.42, 0.12], [0.36, 0.42, 0.12]], front: [0.6, 0.665, -1.965], rear: [0.64, 0.84, 1.9] },
  car_red: { wheels: [-1.208, 1.305, 0.79, 0.321], seats: [[-0.37, 0.53, 0.12], [0.37, 0.53, 0.12], [-0.37, 0.53, 0.95], [0.37, 0.53, 0.95]], front: [0.6, 0.75, -1.74], rear: [0.71, 0.93, 1.77] },
  van_white: { wheels: [-0.875, 0.905, 0.69, 0.295], seats: [[-0.35, 0.72, -0.48], [0.35, 0.72, -0.48]], front: [0.56, 0.72, -1.56], rear: [0.59, 0.85, 1.53], speed: 32 },
  moped: { wheels: [-0.57, 0.57, 0, 0.275], seats: [[0, 0.93, 0.28]], front: [0, 0.86, -0.45], rear: [0, 0.7, 0.81], stance: "ride", single: true, speed: 14 },
  scooter: { wheels: [-0.62, 0.62, 0, 0.23], seats: [[0, 0.82, 0.32]], front: [0, 0.9, -0.43], rear: [0, 0.62, 0.8], single: true, speed: 25 },
}
/** The part of a second in which someone has gone from their seat into the open, and the meters a second at which they do. */
const SETTLES = 0.35
const LEAVES_AT = 1.2
/** Eyes above the top of a seat, and what passengers sit on above the floor of a car. */
export const SEATED_EYES = 0.76
const FLOOR = 0.42
/** Faster than this something knocks people down. */
const KNOCKS_DOWN = 2.5
/** Lux below which a driver has the lamps on, and those above which they are off again. */
const DARK = 15
const BRIGHT = 45
/** Seconds without a hand on the mouse until the view goes back to the front. */
const LOOKS_BACK = 1.1
const GRAVITY = 9.81
/** The part of the grip that a driver uses in a curve, and meters a second for each second that they brake. */
const CAREFUL = 0.45
const BRAKES = 4
/** The speeds at which the gears change. */
const GEARS = [0, 5.5, 11, 18, 27, 200]

const known = new WeakMap<object, Facts>()
/** How a kind drives, or nothing when it does not. */
export function factsOf(def: KindDef, model: string, dims: V3): Facts | null {
  if (!def.drives) return null
  const had = known.get(def)
  if (had) return had
  const own = def.drives === true ? {} : def.drives as Drives, [w, h, d] = dims, lib = KNOWN[model]
  const single = lib?.single ?? w < d * 0.36
  const radius = clamp(h * 0.22, 0.2, 0.5)
  const [front, back, side, r] = lib?.wheels ?? [-d * 0.31, d * 0.31, single ? 0 : w * 0.41, radius]
  const at: { at: V3; radius: number }[] = own.wheels?.map(x => ({ at: [...x.at] as V3, radius: x.radius })) ?? [front, back].flatMap(z => (single ? [0] : [-side, side]).map(x => ({ at: [x, r, z] as V3, radius: r })))
  if (!at.length) throw new Refusal("something without wheels can't drive", { example: "drives: true finds them by the size of the model" })
  const middle = at.reduce((sum, x) => sum + x.at[2], 0) / at.length
  const top = h * 0.34
  const seats = own.seats?.map(x => [...x] as V3) ?? lib?.seats ?? (single ? [[0, h * 0.62, d * 0.12]] as V3[] : [[-w * 0.2, top, 0], [w * 0.2, top, 0], ...(d > 3.4 ? [[-w * 0.2, top, d * 0.22], [w * 0.2, top, d * 0.22]] : [])] as V3[])
  const [fx, fy, fz] = lib?.front ?? [single ? 0 : w * 0.36, h * 0.45, -d / 2 - 0.004], [bx, by, bz] = lib?.rear ?? [single ? 0 : w * 0.38, h * 0.5, d / 2 + 0.004]
  const both = (x: number): number[] => (x ? [-x, x] : [0])
  const facts: Facts = {
    wheels: at.map(x => ({ ...x, wide: single ? 0.3 : 0.42, steers: x.at[2] < middle || at.length === 1 })), seats, single,
    lamps: [
      ...both(fx).map(x => ({ cylinder: [0.042, 0.008], round: 0.002, at: [x, fy, fz], turn: [0, -91.5, 0], material: { color: "#fff1d8", glow: 150000, beam: 30 } })),
      ...both(bx).map(x => ({ box: [0.09, 0.05, 0.008], round: 0.002, at: [x, by, bz], material: { color: "#ff1a08", glow: 350 } })),
    ],
    speed: own.speed ?? lib?.speed ?? (single ? 20 : 40), speeds_up: own.speeds_up ?? (single ? 3.5 : 4.5), steers: own.steers ?? 34, grip: own.grip ?? 1, stance: lib?.stance ?? (single ? "ride" : "drive"),
  }
  known.set(def, facts)
  return facts
}

/** Things that drive are loose, and as heavy as they look. */
export function takeVehicles(kinds: ReadonlyMap<string, KindDef>, sizeOf: (model: KindDef["model"]) => V3 | null): void {
  for (const def of kinds.values()) {
    if (!def.drives) continue
    def.body = "loose"
    const [w, h, d] = sizeOf(def.model) ?? [2, 1.4, 4]
    def.weight ??= Math.round(Math.max(w * h * d * (w < d * 0.36 ? 55 : 110), 40))
  }
}
/** What the engine is told of how a kind drives. */
export function drivesMade(def: KindDef, model: string, dims: V3): object | null {
  const f = factsOf(def, model, dims)
  return f && { wheels: f.wheels, speed: f.speed, speeds_up: f.speeds_up, steers: f.steers * RADIANS, grip: f.grip }
}
/** The model of something that drives, with its lamps, and with wheels for a box. */
export function withWheels(m: ModelMade, f: Facts, box: boolean): ModelMade {
  const parts = f.wheels.map(({ at, radius, wide }) => ({ parts: [{ cylinder: [radius, wide * 0.5], round: 0.02, at: [0, -wide * 0.25, 0], material: { color: "#17181a", rough: 0.85 } }, { cylinder: [radius * 0.55, wide * 0.52], round: 0.01, at: [0, -wide * 0.26, 0], material: { color: "#9b9ea1", rough: 0.35, metal: true } }], at, turn: [0, 0, 90] }))
  const [w, h, d] = m.size
  // The box ends above the middle of the wheels, so that they show.
  const low = Math.max(...f.wheels.map(x => x.at[1] + x.radius * 0.5)), body = { box: [w, h - low, d], round: 0.04, at: [0, low, 0], material: (m.parts?.[0] as { material?: object } | undefined)?.material }
  return { ...m, ...(box ? { parts: [body, ...parts] } : {}), wheels: f.wheels.map(({ at, radius, wide }) => ({ at, radius, wide })), more: f.lamps }
}

const facts = (w: World, t: ThingState): Facts => factsOf(w.kindOf(t), t.model, w.map.sizeOf(t.model))!
export const isVehicle = (w: World, t: ThingState): boolean => !!w.kindOf(t).drives
/** Those in a thing, the driver first. */
export const ridersIn = (w: World, t: ThingState): PersonState[] => [w.s.player, ...w.s.people].filter(p => p.rides?.in === t.name).sort((a, b) => a.rides!.seat - b.rides!.seat)
export const driverOf = (w: World, t: ThingState): PersonState | null => { const p = ridersIn(w, t)[0]; return p?.rides!.seat === 0 ? p : null }
export const vehicleOf = (w: World, p: PersonState): ThingState | null => (p.rides ? w.thing(p.rides.in) : null)
export const speedOf = (t: ThingState): number => host.drivesAt(t.slot).speed

/** What someone reads who looks at one: whether there is a seat left. */
export const seatLeft = (w: World, t: ThingState): number | null => { const taken = ridersIn(w, t).map(p => p.rides!.seat), n = facts(w, t).seats.findIndex((_, i) => !taken.includes(i)); return n < 0 ? null : n }

/** Someone gets into a thing at once, on the first seat that is free. Tells whether there was one. */
export function getIn(w: World, p: PersonState, t: ThingState, wanted?: number): boolean {
  if (!isVehicle(w, t)) throw new Refusal(`nobody can get into ${t.name}`, { at: `kinds/${t.kind}`, example: "drives: true" })
  if (p.rides) getOut(w, p, true)
  const seat = wanted !== undefined && !ridersIn(w, t).some(x => x.rides!.seat === wanted) && wanted < facts(w, t).seats.length ? wanted : wanted === undefined ? seatLeft(w, t) : null
  if (seat === null || t.gone) return false
  const heading = headingOf(t.turn)
  p.rides = { in: t.name, seat, begun: w.s.time, leaves: false, went: heading, view: heading, still: 0 }
  p.posture = "sits"
  p.seat = p.act = null
  p.speed = p.side = p.spin = 0
  p.sneaks = false
  const player = p === w.s.player
  p.stance = seat === 0 || player ? { name: facts(w, t).stance, begun: w.s.time, about: null, to: null } : null
  if (player) { w.s.player.heading = heading; w.s.player.pitch = -0.12; w.s.player.target = null; w.s.player.height = SEATED_EYES }
  seatOne(w, p, t, facts(w, t))
  if (player) view(w, t, 0, 0, true); else showRider(w, p, true)
  w.tale(`${p.name} is in ${t.name}`, `${p.name} gets into ${t.name}`)
  w.emit("door", add(t.at, [0, 0.8, 0]), {}, t.name)
  w.tell(t, "get_in", { by: w.shapeOf(p) })
  return true
}

/** Open ground beside a thing for someone who gets out, on their own side first. */
function besideIt(w: World, t: ThingState, seat: V3): V3 | null {
  const [wide, tall, deep] = w.map.sizeOf(t.model), n = t.slot, side = seat[0] > 0 ? 1 : -1, x = wide / 2 + 0.42
  const turn = headingOf(t.turn), middle = add(t.at, [0, Math.min(tall, 1.4) * 0.6, 0])
  for (const [px, pz] of [[side * x, seat[2]], [-side * x, seat[2]], [side * x, deep * 0.3], [side * x, -deep * 0.3], [-side * x, deep * 0.3], [-side * x, -deep * 0.3], [0, deep / 2 + 0.5], [0, -deep / 2 - 0.5]] as const) {
    const to = add(add(t.at, scale(ahead(turn), -pz)), scale(ahead(turn + Math.PI / 2), px))
    const y = host.top([to[0], t.at[1] + 1.3, to[2]])
    if (y === null || Math.abs(y - t.at[1]) > 0.9) continue
    const at: V3 = [to[0], y, to[2]]
    if (host.overlaps({ at: [at[0], y + 1.05, at[2]], half: [0.2, 0.75, 0.2], turn }, n).length || host.ray(middle, [at[0], middle[1], at[2]], n)) continue
    return at
  }
  return null
}
/** Someone gets out where there is room. Tells whether there was any. `anyway` puts them on top of it when there is none. */
export function getOut(w: World, p: PersonState, anyway = false): boolean {
  const t = vehicleOf(w, p), r = p.rides
  if (!r) return false
  const seat = t ? facts(w, t).seats[r.seat] ?? [0, 0, 0] as V3 : [0, 0, 0] as V3
  const at = t && !t.gone ? besideIt(w, t, seat) : p.at
  if (!at && !anyway) { r.leaves = false; if (p === w.s.player) w.s.player.hint = { text: "There is no room to get out here", until: w.s.time + 2 }; return false }
  p.rides = null
  p.posture = "stands"
  p.stance = null
  p.at = at ?? add(t!.at, [0, w.map.sizeOf(t!.model)[1] + 0.05, 0])
  w.placed.add(p.name)
  if (p === w.s.player) { host.ride(null); host.stand(p.at, true); w.s.player.height = 1.25; w.s.player.velocity = [0, 0, 0] } else if (t) p.heading = headingTo(t.at, p.at)
  if (!t) return true
  if (r.seat === 0) host.drive(t.slot, 0, 0, 0)
  w.tale(`${p.name} is in ${t.name}`, `${p.name} gets out of ${t.name}`)
  w.emit("door", add(t.at, [0, 0.8, 0]), {}, t.name)
  w.tell(t, "get_out", { by: w.shapeOf(p) })
  return true
}

/** The gas that takes something to a stop. */
const stopping = (v: number): number => (Math.abs(v) < 0.5 ? 0 : -Math.sign(v))

/** The player rides, and drives when they have the first seat. */
export function ride(w: World, i: Input): void {
  const p = w.s.player, r = p.rides!, t = vehicleOf(w, p)
  if (!t || t.gone) { getOut(w, p, true); return }
  const v = speedOf(t)
  if (Math.abs(wrapped(i.yaw - r.view)) > 2e-3) r.still = 0
  else r.still += i.dt
  if (i.use && w.s.time > r.begun + SETTLES) r.leaves = !r.leaves
  if (r.leaves && Math.abs(v) < LEAVES_AT) { getOut(w, p); return }
  if (r.seat === 0) { if (r.leaves) host.drive(t.slot, stopping(v), 0, 0); else host.drive(t.slot, i.ahead, i.side, i.brake ? 1 : 0) }
}

/** Tasks that someone does without getting out first. */
const SEATED = new Set<TaskName>(["none", "wait", "lookAt", "lookAround", "act", "drive", "getIn"])
/** A character in a vehicle goes on with what they do. */
export function rideOn(w: World, p: PersonState, dt: number): void {
  const t = vehicleOf(w, p), task = p.task, r = p.rides!, now = w.s.time
  if (!t || t.gone) { getOut(w, p, true); return }
  const drives = r.seat === 0, v = drives ? speedOf(t) : 0
  if (p.act && now >= p.act.begun + p.act.seconds) p.act = null
  if (task.name === "getOut" || !SEATED.has(task.name) || (task.name === "drive" && task.who !== t.name)) {
    if (drives && Math.abs(v) > 0.8) return host.drive(t.slot, stopping(v), 0, 0)
    if (!drives && Math.abs(speedOf(t)) > 0.8) return
    if (!getOut(w, p)) return giveUp(w, p)
    if (task.name === "getOut") finish(w, p)
    return
  }
  if (task.name === "getIn") return finish(w, p)
  if (task.name === "drive" && drives) {
    const how = steer(w, t, task.route!, dt)
    if (how === "there") { host.drive(t.slot, 0, 0, 0); return finish(w, p) }
    if (how === "stuck") { host.drive(t.slot, 0, 0, 0); return giveUp(w, p) }
    if (how.waits && now - (task.until || 0) > 5) { if (task.until) w.emit("horn", add(t.at, [0, 0.8, 0]), { loud: 0.4 }, t.name); task.until = now }
    return host.drive(t.slot, how.gas, how.side, 0)
  }
  if (drives) host.drive(t.slot, stopping(v), 0, 0)
  if (task.name === "lookAt" || task.name === "lookAround") { p.looks = task.from; if (now - task.begun > 1.5) finish(w, p) }
  else if ((task.name === "wait" && now >= task.until) || task.name === "act") finish(w, p)
}

/** Whether someone or another vehicle is right in the way of one that goes `v` meters a second ahead. */
function isBlocked(w: World, t: ThingState, v: number): boolean {
  const [wide, , deep] = w.map.sizeOf(t.model), back = [-t.turn[0], -t.turn[1], -t.turn[2], t.turn[3]] as const, far = Math.max(v, 0) ** 2 / (2 * BRAKES) + 2
  const near = (at: V3, more: number): boolean => { if (flat(at, t.at) > far + deep + more) return false; const [x, y, z] = turned([...back], sub(at, t.at)); return Math.abs(x) < wide / 2 + more && Math.abs(y) < 2 && -z > deep / 2 - 0.2 && -z < deep / 2 + far + more }
  return [w.s.player, ...w.s.people].some(p => !p.rides && p.posture !== "lies" && near(p.at, 0.45)) || w.s.things.some(o => o !== t && isVehicle(w, o) && !o.gone && near(o.at, w.map.sizeOf(o.model)[0] / 2))
}

export const routeOf = (points: V3[], how: { speed?: number; round?: boolean; near?: number } = {}): Route => ({ points, next: 0, round: how.round ?? false, speed: Math.max(how.speed ?? 9, 1), near: how.near ?? 1.5, held: 0, back: 0, tries: 0 })
/** What a driver does now to get along a route: gas and steering from -1 to 1. */
export function steer(w: World, t: ThingState, k: Route, dt: number): { gas: number; side: number; waits: boolean } | "there" | "stuck" {
  const f = facts(w, t), now = w.s.time, heading = headingOf(t.turn), v = speedOf(t), count = k.points.length
  const long = Math.max(...f.wheels.map(x => x.at[2])) - Math.min(...f.wheels.map(x => x.at[2]))
  const isLast = (): boolean => !k.round && k.next === count - 1
  const point = (i: number): V3 => k.points[i % count]!
  for (let n = 0; n < count && !isLast() && flat(t.at, point(k.next)) < Math.max(2.5, Math.abs(v) * 0.5); n++) k.next = (k.next + 1) % count
  const to = point(k.next), d = flat(t.at, to), off = wrapped(headingTo(t.at, to) - heading), last = isLast()
  if (last && (d < k.near || (d < 5 && Math.abs(off) > 1.6))) return Math.abs(v) < 0.5 ? "there" : { gas: stopping(v), side: 0, waits: false }
  if (now < k.back) return { gas: -0.7, side: -Math.sign(off), waits: false }
  // The arc that goes through the next point.
  const bend = 2 * Math.sin(clamp(off, -Math.PI / 2, Math.PI / 2)) / Math.max(d, 1.5)
  const most = Math.min(f.steers * RADIANS, Math.atan(long * GRAVITY * f.grip * 1.25 / Math.max(v * v, 0.1)))
  const side = clamp(Math.atan(long * bend) / most, -1, 1)
  const curve = (r: number): number => Math.sqrt(CAREFUL * GRAVITY * f.grip * Math.max(r, 2))
  let want = Math.min(k.speed, f.speed, curve(1 / Math.max(Math.abs(bend), 1e-3)))
  if (last) want = Math.min(want, Math.sqrt(2 * BRAKES * 0.7 * Math.max(d - k.near * 0.6, 0)) + 0.6)
  else {
    const turn = Math.abs(wrapped(headingTo(to, point(k.next + 1)) - headingTo(t.at, to)))
    if (turn > 0.15) want = Math.min(want, Math.sqrt(curve(5 / Math.tan(Math.min(turn, 2.6) / 2)) ** 2 + 2 * BRAKES * Math.max(d - 4, 0)))
  }
  const waits = isBlocked(w, t, v)
  if (waits) want = 0
  k.held = want > 1 && Math.abs(v) < 0.3 ? k.held + dt : Math.max(k.held - dt, 0)
  if (k.held > 1.3) { k.held = 0; k.back = now + 1.7; if (++k.tries > 5) return "stuck" }
  const gas = want - v
  return { gas: gas < 0 && v < 0.6 ? 0 : clamp(gas * 0.7, -1, 1), side, waits }
}

/** Where someone in a vehicle is now. */
function seatOne(w: World, p: PersonState, t: ThingState, f: Facts): void {
  const r = p.rides!, player = p === w.s.player, sits = r.seat > 0 && !player
  p.at = add(t.at, turned(t.turn, add(f.seats[r.seat]!, [0, sits ? -FLOOR : 0, 0])))
  if (!player) p.heading = headingOf(t.turn)
}

const has = new WeakMap<object, boolean>()
/** Whether a game has anything that drives, so that the others do not look for it in each tick. */
function any(w: World): boolean {
  let yes = has.get(w.files)
  if (yes === undefined) has.set(w.files, yes = [...w.files.kinds.values()].some(k => k.drives))
  return yes
}

/** After the physics: those who ride go along, people are hit, and motors, tires and lamps go on. */
export function drive(w: World, dt: number): void {
  if (!any(w)) return
  for (const t of w.s.things) if (isVehicle(w, t)) {
    if (t.gone) { if (t.runs) quiet(w, t); continue }
    const f = facts(w, t), how = host.drivesAt(t.slot), driver = driverOf(w, t)
    if (!driver && how.gas) host.drive(t.slot, 0, 0, 0)
    for (const p of ridersIn(w, t)) {
      seatOne(w, p, t, f)
      if (p === w.s.player) view(w, t, how.speed, dt)
      else showRider(w, p)
    }
    hitThose(w, t, how.speed)
    hum(w, t, driver, how, f)
    lamps(w, t, driver)
  }
}

/** Tells the engine where a character is who rides in something. */
const showRider = (w: World, p: PersonState, placed = false): void => host.person(p.slot, p.at, p.heading, 0, 0, false, DOING.ride, p.rides!.seat > 0 ? FLOOR : 0, w.eyes(p)[1] - p.at[1], p.looks, placed)

/** The player's view turns with what they ride in, and goes back to its front when no hand moves it. */
function view(w: World, t: ThingState, v: number, dt: number, placed = false): void {
  const p = w.s.player, r = p.rides!, now = headingOf(t.turn), deep = w.map.sizeOf(t.model)[2]
  p.heading = wrapped(p.heading + wrapped(now - r.went))
  r.went = now
  if (r.still > LOOKS_BACK && Math.abs(v) > 1.5) {
    const part = 1 - Math.exp(-2.4 * dt)
    p.heading = wrapped(p.heading + wrapped(now - p.heading) * part)
    p.pitch += (-0.12 - p.pitch) * part
  }
  r.view = p.heading
  p.velocity = host.where(t.slot).speed
  p.grounded = true
  p.height = SEATED_EYES
  host.ride({ thing: t.slot, at: p.at, heading: now, eyes: SEATED_EYES, back: Math.max(deep + 2.6, w.hands.camera_back), up: 0.95, placed })
}

/** Knocks people down who are in the way, and tells the rules of both. */
function hitThose(w: World, t: ThingState, v: number): void {
  if (Math.abs(v) < KNOCKS_DOWN) return
  const [wide, tall, deep] = w.map.sizeOf(t.model), speed = host.where(t.slot).speed, much = size(speed), way = scale(speed, 1 / Math.max(much, 1e-6))
  for (const p of [w.s.player, ...w.s.people]) {
    if (p.rides || p.posture === "lies" || flat(p.at, t.at) > deep + 2 || !w.isThere(p) || w.s.time < (p.struck ?? 0)) continue
    const [x, y, z] = turned([-t.turn[0], -t.turn[1], -t.turn[2], t.turn[3]], sub(p.at, t.at))
    if (Math.abs(x) > wide / 2 + 0.2 || Math.abs(z) > deep / 2 + 0.25 + much * 0.05 || y > tall || y < -1.6 || dot(sub(p.at, t.at), way) < 0) continue
    p.struck = w.s.time + 1
    const at = add(p.at, [0, 0.8, 0]), normal = scale(way, -1)
    w.emit("thud", at, { loud: clamp(much / 5, 0.5, 3) }, t.name)
    if (p === w.s.player) host.shove([way[0] * much * 1.1, 2, way[2] * much * 1.1])
    else w.fall(p, scale(way, much * 0.9))
    w.tell(t, "hit", { speed: much, at, normal, part: null, other: w.shapeOf(p) })
    w.tell(p, "hit", { speed: much, at, normal: way, part: "body", other: w.shapeOf(t) })
  }
}

const quiet = (w: World, t: ThingState): void => { for (const name of ["motor", "tires", "skid"]) w.emit(name, t.at, { on: false }, t.name); t.runs = false }
/** The motor, the tires on the ground, and those that slide. */
function hum(w: World, t: ThingState, driver: PersonState | null, how: { speed: number; slides: number; gas: number }, f: Facts): void {
  const v = Math.abs(how.speed)
  if (!driver && v < 0.3) { if (t.runs) quiet(w, t); return }
  t.runs = true
  const g = Math.max(GEARS.findIndex(x => x > v / f.speed * 40) - 1, 0), low = GEARS[g]!, high = GEARS[g + 1]!
  const pitch = (1 + (g ? 0.9 : 0) + clamp((v / f.speed * 40 - low) / (Math.min(high, 45) - low), 0, 1) * (g ? 1.5 : 2.2) + Math.abs(how.gas) * 0.35) * (f.single ? 1.7 : 1)
  const loop = (name: string, loud: number, high = 1): void => w.emit(name, t.at, { on: loud > 0.02, loud, pitch: high }, t.name)
  loop("motor", driver ? 0.35 + 0.65 * Math.abs(how.gas) : 0, pitch)
  loop("tires", clamp(v / 16, 0, 1.6), 0.4 + v / 14)
  loop("skid", how.slides > 1.8 && v > 1 ? clamp((how.slides - 1.2) / 6, 0.1, 1) : 0)
}

/** A driver has the lamps on while it is dark around them, unless the pose of the kind says when. */
export function lamps(w: World, t: ThingState, driver: PersonState | null, now = false): void {
  if (t.own_light || (!now && (w.s.tick + t.slot) % 20)) return
  const lux = driver ? host.light(add(t.at, [0, w.map.sizeOf(t.model)[1] + 1.5, 0]), w.s.player.heading) : 1e6
  const lit = t.lit ? lux < BRIGHT : lux < DARK
  if (lit === t.lit) return
  t.lit = lit
  host.model(t.slot, lit ? t.model : unlit(t.model))
}
/** Everyone who rides is where they sit, also before the first tick after a change of the files or a saved game. */
export function seatAll(w: World): void {
  for (const p of [w.s.player, ...w.s.people]) {
    const t = vehicleOf(w, p)
    if (!t) continue
    seatOne(w, p, t, facts(w, t))
    if (p === w.s.player) view(w, t, 0, 0)
    else showRider(w, p)
  }
}
/** At the beginning nobody has the lamps on. */
export const lampsOff = (w: World): void => { if (any(w)) for (const t of w.s.things) if (isVehicle(w, t)) lamps(w, t, null, true) }

/** Whoever drove something that a change of the files took away is on foot. */
export const isLost = (w: World, p: PersonState): boolean => p.rides != null && !(w.thing(p.rides.in) && isVehicle(w, w.thing(p.rides.in)!) && (facts(w, w.thing(p.rides.in)!).seats.length > p.rides.seat))

/** A new task of driving along points. */
export const driveTask = (car: string, points: V3[], how?: { speed?: number; round?: boolean }): Partial<ReturnType<typeof resting>> & { name: "drive" } => ({ name: "drive", who: car, route: routeOf(points, how), until: 0 })
