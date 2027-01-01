/**
 * Where the camera is in each tick: in the player's eyes or behind them, where the engine has it by itself, or above them, at their
 * side, at fixed places of the level or where a cutscene has it. All of it is worked out here, with and without a picture, so that a
 * test finds what is wrong with it. pkg/game/film.blood takes it over.
 */
import { bodyOf } from "./animals.js"
import { clothOn } from "./cloth.js"
import type { PlayerDef } from "./defs.js"
import { ANYBODY } from "./figures.js"
import { host } from "./host.js"
import type { V3 } from "./host.js"
import { Refusal, unknown } from "./refusal.js"
import { cameraValues } from "./rendering.js"
import { layoutSize } from "./ui.js"
import { graphics, ui } from "./devices.js"
import { headingOf, add, ahead, clamp, distance, headingTo, mix, RADIANS, scale, sub, turned, unit, wrapped } from "./vec.js"
import type { World } from "./world.js"

export type ViewName = "eyes" | "behind" | "above" | "angle" | "side" | "fixed"
/** Angles are in degrees. `fov` is null for that of the scene, and `on` is what a view from outside looks at in place of the player. */
export interface ViewState { name: ViewName; far: number; turn: number; down: number; fov: number | null; on?: string | V3; height?: number; right?: number }
/** Where a camera is and what it takes in. Angles are in radians. One that films someone is sharp at `sharp` meters, and all else is `soft` where they are close. */
export interface Pose { roll?: number; eye: V3; yaw: number; pitch: number; fov: number; sharp?: number; soft?: boolean }
/** A number that goes from one value to another. */
interface Glide { from: number; to: number; begun: number; seconds: number }

export interface CameraState {
  manual?: Pose
  /** Seconds since the place began on the clock of whoever plays, which slow motion does not slow down. */
  time: number
  view: ViewState
  /** The view that the files of the game asked for at the beginning, as text. */
  given: string
  /** The way that it looks now, in degrees, while it turns to that of the view. */
  turned: number
  /** What a camera above or beside the player looks at. */
  at: V3
  /** How much nearer the wheel brought it. */
  wheel: number
  pose: Pose
  /** From where it goes to another view. */
  blend: { from: Pose; begun: number; seconds: number } | null
  /** Meters above the feet that the world is cut off at, and until when it stays so with nothing in the way. */
  cut: number | null
  cut_until: number
  zoom: Glide
  pace: Glide
  bars: Glide
  fade: Glide & { color: string }
  blur: Glide
  focus: string | V3 | null
  shake: { much: number; begun: number; seconds: number } | null
  /** Whether the next picture comes after a cut to another camera. */
  jumps: boolean
  /** The area whose fixed camera shows, and the way that the keys or the stick went, and the camera that they went by. */
  area: string | null
  steer: { way: number; yaw: number } | null
  /** Where the player of a view from the side is along the way that the camera looks. */
  lane: number | null
}

/** Meters, degrees, and what each view takes in from top to bottom. */
const VIEWS: Record<ViewName, ViewState> = {
  eyes: { name: "eyes", far: 0, turn: 0, down: 0, fov: null },
  behind: { name: "behind", far: 0, turn: 0, down: 0, fov: null },
  above: { name: "above", far: 16, turn: 0, down: 72, fov: 35 },
  angle: { name: "angle", far: 20, turn: 45, down: 40, fov: 28 },
  side: { name: "side", far: 11, turn: 0, down: 6, fov: 35 },
  fixed: { name: "fixed", far: 0, turn: 0, down: 0, fov: 50 },
}
/** Meters above the feet that a camera looks at which looks on from the side. From elsewhere it looks at the middle of the player. */
const LOOKS_AT_SIDE = 1.7
/** Meters above the feet that the world is cut off at when something is before the camera, and those of walls toward the camera for `ANYBODY`. */
const CUT = 2.35
const CUT_LEAST = 0.95
/** How steeply walls get lower towards the camera, and how far from the player's middle they are down to the least. */
const CUT_STEEP = 1.5
const CUT_BESIDE = 0.2
/** Meters before the player where a view from the side cuts. */
const CUT_SIDE = 1.1
/** Seconds that a cut stays after nothing is in the way any more. */
const CUT_STAYS = 0.4
/** How fast it comes, how fast a camera follows, and how far ahead of someone who runs it looks, in seconds of their way. */
const CUTS = 7
const FOLLOWS = 6
const LEADS = 0.28
/** How fast it turns to another side. */
const TURNS = 8
/** How steeply `orbit` can have it look up and down, in degrees. */
const STEEPEST = 85
/** Nothing is cut off beyond this. */
const FAR = 1e9
/** The f-number of a lens that lets all but one distance go soft, at the full strength of `focus`. */
const OPEN = 0.9
/** That of a close shot of someone in a cutscene or a dialogue. */
const PORTRAIT = 1.8

const still = (x: number): Glide => ({ from: x, to: x, begun: 0, seconds: 0 })
const ease = (t: number): number => t * t * (3 - 2 * t)
const value = (g: Glide, time: number): number => g.seconds <= 0 || time >= g.begun + g.seconds ? g.to : mix(g.from, g.to, ease(clamp((time - g.begun) / g.seconds, 0, 1)))
const glide = (g: Glide, to: number, seconds: number, time: number): Glide => ({ from: value(g, time), to, begun: time, seconds })

/** What `camera_...` in game.ts says about a view. Another view than that of game.ts has its own numbers. */
function viewOf(name: ViewName, h: PlayerDef, own: boolean, more: Partial<ViewState> = {}): ViewState {
  if (!Object.hasOwn(VIEWS, name)) throw unknown("view", name, Object.keys(VIEWS))
  const from = own ? { ...(h.camera_far === undefined ? {} : { far: h.camera_far }), ...(h.camera_turn === undefined ? {} : { turn: h.camera_turn }), ...(h.camera_down === undefined ? {} : { down: h.camera_down }), ...(h.camera_fov === undefined ? {} : { fov: h.camera_fov }) } : {}
  return { ...VIEWS[name], ...from, ...more }
}
const first = (w: World): ViewState => { const h = w.files.game.player ?? {}; const name = w.def.view ?? h.view ?? "eyes"; return viewOf(name, h, name === (h.view ?? "eyes")) }

export function freshCamera(): CameraState {
  return {
    time: 0, view: VIEWS.eyes, given: "", turned: 0, at: [0, 0, 0], wheel: 1, pose: { eye: [0, 0, 0], yaw: 0, pitch: 0, fov: 0.9 }, blend: null, cut: null, cut_until: 0,
    zoom: still(1), pace: still(1), bars: still(0), fade: { ...still(0), color: "#000000" }, blur: still(0), focus: null, shake: null, jumps: true, area: null, steer: null, lane: null,
  }
}

/** Whether the camera looks on from outside, so that the keys go by it and the player turns to where they go. */
export const looksOn = (w: World): boolean => { const { name } = w.s.camera.view; return name !== "eyes" && name !== "behind" }
/** Whether the player has no body, and only the camera and the pointer move. */
export const isBodiless = (w: World): boolean => w.files.game.player?.figure === "none"
/** Whether the mouse points at the world. */
export const hasPointer = (w: World): boolean => {
  const h = w.files.game.player ?? {}
  return !w.s.cutscene && looksOn(w) && (h.pointer ?? (h.click_to_walk === true || isBodiless(w) || w.s.camera.view.name === "above" || w.s.camera.view.name === "angle"))
}
/** An angle view can give the mouse and right stick to the game's orbit controls. */
export const hasOrbitInput = (w: World): boolean => w.s.camera.view.name === "angle" && w.files.game.player?.pointer === false && !w.s.cutscene && !w.s.talk
export const pace = (w: World): number => value(w.s.camera.pace, w.s.camera.time)

// --- Poses

const toward = (eye: V3, at: V3, fov: number): Pose => { const d = sub(at, eye); return { eye, yaw: headingTo(eye, at), pitch: Math.atan2(d[1], Math.hypot(d[0], d[2])), fov } }
export const mixed = (a: Pose, b: Pose, t: number): Pose => ({
  eye: add(a.eye, scale(sub(b.eye, a.eye), t)), yaw: a.yaw + wrapped(b.yaw - a.yaw) * t, pitch: mix(a.pitch, b.pitch, t), fov: 2 * Math.atan(mix(Math.tan(a.fov / 2), Math.tan(b.fov / 2), t)),
  ...(a.sharp && b.sharp ? { sharp: mix(a.sharp, b.sharp, t), soft: t < 0.5 ? a.soft : b.soft } : {}),
})

/** The view from the player's eyes or from behind them, where the engine has it. */
function ownPose(w: World, v: ViewState): Pose {
  const p = w.s.player
  const fov = v.fov ? v.fov * RADIANS : host.lens()
  const shoulder = v.name === "behind" ? w.shoulder : null
  return { eye: shoulder ? host.camera(p.heading, p.pitch, shoulder) : w.eyes(p), yaw: p.heading, pitch: p.pitch, fov }
}
/** Where a view of the player looks from now. */
function posed(w: World): Pose {
  const c = w.s.camera
  const v = c.view
  if (v.name === "eyes" || v.name === "behind") return ownPose(w, v)
  if (v.name === "fixed") {
    const def = c.area && w.def.cameras?.[c.area]
    if (def) return framed(w, def).pose
  }
  const [yaw, pitch] = [c.turned * RADIANS, -v.down * RADIANS]
  if (v.height !== undefined) {
    // Use the same swept camera as the shoulder view so the lens stays inside the room.
    const eye = host.camera(yaw, pitch, [v.far * c.wheel, v.right ?? 0, v.height - w.s.player.height])
    return { eye, yaw, pitch, fov: (v.fov ?? 40) * RADIANS }
  }
  const at = v.on === undefined ? add(c.at, [0, isBodiless(w) ? 0 : v.name === "side" ? LOOKS_AT_SIDE : w.built(w.s.player).height / 2, 0]) : w.middle(v.on)
  return { eye: sub(at, scale(ahead(yaw, pitch), v.far * c.wheel)), yaw, pitch, fov: (v.fov ?? 40) * RADIANS }
}

// --- Cameras by relation: those of fixed views and of cutscenes

/** What `CameraPlace` in ichor.d.ts tells about each part. */
export interface CameraDef {
  look: any
  size?: "face" | "chest" | "body" | "wide"
  from?: number | string | V3
  over?: any
  shoulder?: "left" | "right"
  up?: number
  fov?: number
  follow?: boolean
}
/** Meters that the picture is high at `ANYBODY`, how far below the eyes its middle is, and the lens that shows them so. */
const SIZES = { face: [0.52, 0.04, 26], chest: [0.95, 0.2, 30], body: [2.35, 0.72, 38], wide: [5.2, 0.5, 48] } as const
const SIDES: Record<string, number> = { front: 0, front_right: 40, right: 90, behind: 180, left: -90, front_left: -40 }
/** The part of the picture that the bars of a cutscene leave, from top to bottom. */
const BETWEEN = 16 / 9 / 2.39
/** Meters around a lens that have to be free. */
export const LENS = 0.13

/** Someone or something that a camera looks at: its middle or the eyes, how large it is, and where its front looks. `body` is for a person or an animal: how tall and how large they are beside `ANYBODY`. */
function subject(w: World, what: any): { at: V3; name: string | null; front: number; body: { tall: number; large: number } | null; tall: number } {
  const x = w.meant(what)
  if (!x) { const at = w.point(what); return { at: add(at, [0, Array.isArray(what) ? 0 : 1.1, 0]), name: null, front: 0, body: null, tall: 2.2 } }
  if (!("home" in x)) {
    const { height } = w.built(x)
    return { at: w.eyes(x), name: x.name, front: x.heading, body: { tall: height / ANYBODY.height, large: Math.max(height, bodyOf(w, x)?.long ?? 0) / ANYBODY.height }, tall: height }
  }
  const [wide, tall, deep] = w.map.sizeOf(x.model)
  return { at: add(x.at, turned(x.turn, [0, tall / 2, 0])), name: x.name, front: headingOf(x.turn), body: null, tall: Math.max(tall, Math.max(wide, deep) * 0.6) }
}
export interface Framed { pose: Pose; at: V3; name: string | null; /** The part of the way from what it looks at to where it would be that is free. */ free: number; far: number }

/** Whether a camera stands at a spot or a point, and does not go along with what it looks at. */
const standsAt = (c: CameraDef): boolean => Array.isArray(c.from) || (typeof c.from === "string" && !Object.hasOwn(SIDES, c.from))

/** Where a camera is that is told by what it looks at. `turn` is the front of that as it was when the shot began. */
export function framed(w: World, c: CameraDef, turn?: number): Framed {
  const s = subject(w, c.look)
  const size = SIZES[c.size ?? (s.body ? "chest" : "wide")]
  const placed = standsAt(c)
  const lens = (c.fov ?? (placed && !c.size ? 42 : size[2])) * RADIANS
  const high = s.body ? size[0] * s.body.large : c.size === "face" ? s.tall * 1.3 : c.size === "chest" ? s.tall * 2 : c.size === "body" ? s.tall * 3 : Math.max(s.tall * 5, 2.4)
  const at = s.body ? add(s.at, [0, -size[1] * s.body.tall, 0]) : s.at
  const past = s.name ? w.numberOf(s.name) : -1
  const shown = w.s.cutscene && w.files.cutscenes.get(w.s.cutscene.name)?.bars !== false ? BETWEEN : 1
  const lensed = (pose: Pose, soft: boolean): Pose => ({ ...pose, sharp: Math.max(distance(pose.eye, s.at) - (s.body ? 0.08 : 0), 0.2), soft })
  const free = (from: V3, to: V3): number => { const hit = host.ray(from, to, past); return hit ? Math.max(hit.share - (LENS + 0.05) / Math.max(distance(from, to), 0.1), 0) : 1 }
  if (c.over !== undefined) {
    const o = subject(w, c.over)
    const way = headingTo(o.at, s.at)
    const side = c.shoulder === "left" ? -1 : 1
    const goal = add(add(add(o.at, scale(ahead(way), -1.2)), scale(ahead(way + (Math.PI / 2) * side), 0.52)), [0, c.up ?? 0.06, 0])
    const share = free(o.at, goal)
    const eye = add(o.at, scale(sub(goal, o.at), share))
    // The one who is looked at is a little off the middle, away from the shoulder.
    const pose = toward(eye, add(s.at, [0, -0.12, 0]), (c.fov ?? 27) * RADIANS)
    return { pose: lensed({ ...pose, yaw: pose.yaw - side * 0.05 }, true), at: s.at, name: s.name, free: share, far: distance(eye, s.at) }
  }
  if (placed) {
    const eye = add(w.point(c.from), [0, c.up ?? (Array.isArray(c.from) ? 0 : 1.6), 0])
    const far = distance(eye, at)
    return { pose: lensed(toward(eye, at, c.size && c.fov === undefined ? clamp(2 * Math.atan(high / 2 / shown / far), 6 * RADIANS, 70 * RADIANS) : lens), false), at, name: s.name, free: 1, far }
  }
  const angle = typeof c.from === "string" ? SIDES[c.from]! : (c.from as number | undefined) ?? 30
  const far = high / 2 / shown / Math.tan(lens / 2)
  const goal = add(add(at, scale(ahead((turn ?? s.front) + angle * RADIANS), far)), [0, c.up ?? (s.body ? size[1] * s.body.tall * 0.6 : far * 0.25), 0])
  const share = free(at, goal)
  return { pose: lensed(toward(add(at, scale(sub(goal, at), share)), at, lens), c.size === "face" || (s.body !== null && c.size !== "wide" && c.size !== "body")), at, name: s.name, free: share, far }
}
/** Whether a camera that goes along with someone or something was put somewhere with it. */
export const wasPut = (w: World, c: CameraDef): boolean => !standsAt(c) && [c.look, c.over].some(what => { const x = what === undefined ? null : w.meant(what); return x !== null && w.was_put.has(x.name) })
/** The front of what a camera looks at. */
export const frontOf = (w: World, c: CameraDef): number => subject(w, c.look).front

// --- The pointer

/** Where a ray from the camera through a point of the picture goes, from the first place that is not cut off. */
export function rayThrough(w: World, x: number, y: number, pose = w.s.camera.pose): { from: V3; way: V3 } {
  const { eye, yaw, pitch, fov, roll = 0 } = pose
  const [width, height] = w.size
  const half = Math.tan(fov / 2)
  const [u, v] = [((x / width) * 2 - 1) * half * (width / height), (1 - (y / height) * 2) * half]
  const forward = ahead(yaw, pitch), right = ahead(yaw + Math.PI / 2), up = ahead(yaw, pitch + Math.PI / 2)
  const cos = Math.cos(roll), sin = Math.sin(roll)
  const way = unit(add(forward, add(scale(right, u * cos + v * sin), scale(up, v * cos - u * sin))))
  const s = section(w)
  const over = s ? s.way[0] * eye[0] + s.way[1] * eye[1] + s.way[2] * eye[2] - s.from : 0
  const down = s ? -(s.way[0] * way[0] + s.way[1] * way[1] + s.way[2] * way[2]) : 0
  return { from: over > 0 && down > 1e-4 ? add(eye, scale(way, over / down)) : [...eye], way }
}
/** What the mouse points at: a thing, someone, or a place in the world. */
export function pointed(w: World, x: number, y: number): { at: V3 | null; over: string | null } {
  let { from, way } = rayThrough(w, x, y)
  let hit = host.ray(from, add(from, scale(way, 300)))
  // Walls that are cut off are pointed through.
  const s = section(w)
  for (let k = 0; s && hit && hit.thing < 0 && k < 8; k++) {
    const at = add(from, scale(way, hit.share * 300))
    const off = s.slope[0] * at[0] + s.slope[1] * at[1] + s.slope[2] * at[2] - s.slope_from
    if (off <= 0 || at[1] <= s.least) break
    from = add(at, scale(way, 0.02))
    hit = host.ray(from, add(from, scale(way, 300)))
  }
  let far = hit ? hit.share * 300 : Infinity
  let over = hit && hit.thing >= 0 ? w.slots[hit.thing]!.name : null
  // What is thin or carried is no body that a ray meets, and neither are people.
  for (const p of w.s.people) {
    const middle = w.topOf(p) / 2, animal = bodyOf(w, p)
    const d = meets(from, way, add(p.at, [0, middle, 0]), animal ? Math.max(animal.long, animal.wide) / 2 : 0.32, middle + 0.05)
    if (d < far) { far = d; over = p.name }
  }
  for (const t of w.s.things) {
    if (t.gone || t.holder || !t.shown || t.cloth || w.kindOf(t).body !== "thin") continue
    const [a, b, c] = w.map.sizeOf(t.model)
    const d = meets(from, way, add(t.at, turned(t.turn, [0, b / 2, 0])), Math.max(Math.min(Math.max(a, c) / 2, 0.8), 0.12), Math.max(b / 2, 0.12))
    if (d < far) { far = d; over = t.name }
  }
  const cloth = clothOn(w, from, way, Math.min(far, 300))
  if (cloth) return { at: cloth.at, over: cloth.thing.name }
  return { at: far < Infinity ? add(from, scale(way, far)) : null, over }
}
/** The point of the picture that shows a place in the world, or null when that is out of view. */
export function shownAt(w: World, at: V3, pose = w.s.camera.pose): [number, number] | null {
  const { eye, yaw, pitch, fov, roll = 0 } = pose
  const dot = (a: V3, b: V3): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
  const d = sub(at, eye), z = dot(d, ahead(yaw, pitch)), half = Math.tan(fov / 2), [width, height] = w.size
  if (z < 0.05) return null
  const u = dot(d, ahead(yaw + Math.PI / 2)), v = dot(d, ahead(yaw, pitch + Math.PI / 2))
  const cos = Math.cos(roll), sin = Math.sin(roll)
  const x = ((u * cos - v * sin) / z / half / (width / height) + 1) / 2, y = (1 - (v * cos + u * sin) / z / half) / 2
  return x < 0 || x > 1 || y < 0 || y > 1 ? null : [x * width, y * height]
}
/** How far along a ray it comes by an upright body, or infinity when it goes past it. */
function meets(from: V3, way: V3, middle: V3, wide: number, half: number): number {
  const d = sub(middle, from)
  const level = way[0] * way[0] + way[2] * way[2]
  // The nearest place over the ground, and for a steep ray that where it is as high as the body.
  const t = level > 0.02 ? clamp((d[0] * way[0] + d[2] * way[2]) / level, 0, 300) : d[1] / (way[1] || -1)
  let best = Infinity
  for (const k of [t, way[1] ? (d[1] + half) / way[1] : t, way[1] ? d[1] / way[1] : t]) {
    if (k <= 0) continue
    const at = add(from, scale(way, k))
    if (Math.hypot(at[0] - middle[0], at[2] - middle[2]) <= wide && Math.abs(at[1] - middle[1]) <= half + 0.05) best = Math.min(best, k)
  }
  return best
}

// --- What is cut off

interface Cut { way: V3; from: number; slope: V3; slope_from: number; least: number }
/** The planes that the world is cut off at, or null when all of it shows. */
function section(w: World): Cut | null {
  const c = w.s.camera
  if (c.cut === null || w.filming || c.manual) return null
  const [feet, back] = [c.at, ahead(c.turned * RADIANS + Math.PI)]
  const dot = (a: V3, b: V3): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
  // On its way to another view a camera may still be in the room, below the cut.
  const far = c.view.name === "side" ? dot(back, c.pose.eye) - dot(back, feet) : c.pose.eye[1] - feet[1]
  if (c.blend && far <= c.cut) return null
  if (c.view.name === "side") return { way: back, from: dot(back, feet) + c.cut, slope: [0, 1, 0], slope_from: FAR, least: FAR }
  // Walls toward the camera are cut lower, down to where someone behind them can still be seen.
  const slope = unit([back[0] * CUT_STEEP, 1, back[2] * CUT_STEEP])
  const top = feet[1] + c.cut
  const least = top - CUT + CUT_LEAST * w.sizeOf(w.s.player)
  return { way: [0, 1, 0], from: top, slope, slope_from: dot(slope, add([feet[0], least, feet[2]], scale(back, CUT_BESIDE))), least }
}
/** Cuts the world off while a roof or a wall is between the camera and the player. */
function open(w: World, dt: number): void {
  const c = w.s.camera
  const { name } = c.view
  const h = w.files.game.player ?? {}
  if ((name !== "above" && name !== "angle" && name !== "side") || h.camera_cut === false) { c.cut = null; return }
  const side = name === "side"
  const { eye } = posed(w)
  const back = ahead(c.turned * RADIANS + Math.PI)
  const off = sub(eye, c.at)
  // As far up, or to the camera, as the camera itself is, where the cut begins.
  const whole = Math.max(side ? off[0] * back[0] + off[2] * back[2] : off[1], 3)
  const goal = typeof h.camera_cut === "number" ? h.camera_cut : side ? CUT_SIDE : CUT
  // A camera that jumps finds the world cut off already.
  const at_once = dt === 0 || c.jumps
  if (w.s.tick % 6 === 0 || at_once) {
    const tall = w.sizeOf(w.s.player), chest = add(c.at, [0, isBodiless(w) ? 0.2 : 1.1 * tall, 0])
    const blocked = (!side && !!host.ray(add(c.at, [0, 1.2 * tall, 0]), add(c.at, [0, whole + 1, 0]))) || [[0, 0.5 * tall, 0], [0.5, 0, 0], [-0.5, 0, 0]].some(d => { const to = add(chest, d as V3); const hit = host.ray(eye, to); return hit !== null && hit.thing < 0 && hit.share < 0.985 })
    if (blocked) c.cut_until = c.time + CUT_STAYS
  }
  if (c.time < c.cut_until || (dt === 0 && c.cut_until > 0)) c.cut = at_once ? goal : mix(c.cut ?? whole, goal, 1 - Math.exp(-CUTS * dt))
  else if (c.cut !== null) { c.cut = c.cut + (c.cut - goal + 0.4) * CUTS * dt; if (c.cut >= whole) c.cut = null }
}

// --- Time

/** The same shake for the same moment, without a jump between two moments. */
const waver = (t: number, k: number): number => Math.sin(t * 31 + k * 2.1) * 0.5 + Math.sin(t * 47.3 + k * 4.7) * 0.33 + Math.sin(t * 73.1 + k) * 0.17
function shaken(w: World, p: Pose): Pose {
  const { shake: s, time } = w.s.camera
  if (!s || time >= s.begun + s.seconds) return p
  const k = s.much * 0.035 * (1 - (time - s.begun) / s.seconds) ** 2 * (p.fov / 0.9)
  return { ...p, yaw: p.yaw + waver(time, 1) * k, pitch: p.pitch + waver(time, 5) * k }
}

/** Moves the camera on by some seconds of whoever plays, and tells the engine where it is. */
export function direct(w: World, dt: number): void {
  const c = w.s.camera
  c.time += dt
  const p = w.s.player, put = w.was_put.has(p.name)
  c.turned += wrapped((c.view.turn - c.turned) * RADIANS) / RADIANS * (1 - Math.exp(-TURNS * dt))
  if (c.view.name === "fixed") {
    const area = [w.map.areaOf(p.at), c.area, ...Object.keys(w.def.cameras ?? {})].find(a => a && w.def.cameras?.[a]) ?? null
    if (area !== c.area || (area && wasPut(w, w.def.cameras![area]!))) { c.area = area; c.jumps = true }
  } else if (looksOn(w)) {
    // Rooms have a floor of one height, so steps are followed more slowly than ways.
    const lead = isBodiless(w) ? [0, 0, 0] as V3 : scale([p.velocity[0], 0, p.velocity[2]], LEADS)
    const goal = add(p.at, lead)
    if (dt === 0 || put) c.at = [...p.at]
    else { const k = 1 - Math.exp(-FOLLOWS * dt), up = 1 - Math.exp(-FOLLOWS * 0.6 * dt); c.at = [mix(c.at[0], goal[0], k), mix(c.at[1], goal[1], up), mix(c.at[2], goal[2], k)] }
    if (put && !w.filming) c.jumps = true
  }
  if (!w.filming) open(w, dt)
  let pose = w.filming ?? c.manual ?? posed(w)
  if (c.blend) {
    const t = (c.time - c.blend.begun) / c.blend.seconds
    if (t >= 1) c.blend = null
    else pose = mixed(c.blend.from, pose, ease(clamp(t, 0, 1)))
  }
  const zoom = value(c.zoom, c.time)
  if (zoom !== 1) pose = { ...pose, fov: 2 * Math.atan(Math.tan(pose.fov / 2) / zoom) }
  c.pose = pose
  const directed = w.filming !== null || !!c.manual || c.blend !== null || looksOn(w)
  // Whoever plays may have turned this off. The pointer goes by the camera at rest, so the world is the same either way.
  const seen = graphics.camera_shake ? shaken(w, pose) : pose
  const s = section(w)
  const blur = value(c.blur, c.time)
  const sharp = blur > 0 && c.focus ? distance(pose.eye, w.middle(c.focus)) : (w.filming && pose.sharp) || 0
  // With all in the picture as far away as from above, a lens has nothing to blur.
  const aperture = blur > 0 ? 4 * (OPEN / 4) ** blur : w.filming && pose.soft ? PORTRAIT : directed && !w.filming && c.view.name !== "fixed" ? 0 : -1
  // Who looks on at a player from far away hears what that player hears. Without one there is only the camera.
  const ear = w.filming || c.manual || c.view.name === "fixed" || isBodiless(w) ? pose.eye : w.eyes(p)
  const [back, right, up] = w.shoulder ?? [0, 0, 0]
  const film = [
    directed ? 1 : 0, ...pose.eye, ...(directed ? [seen.yaw, seen.pitch] : [seen.yaw - pose.yaw, seen.pitch - pose.pitch]), directed || zoom !== 1 || c.view.fov ? pose.fov : 0, pose.roll ?? 0, sharp, aperture, c.jumps ? 1 : 0, pace(w),
    ...(s ? [...s.way, s.from, ...s.slope, s.slope_from, s.least] : [0, 1, 0, FAR, 0, 1, 0, FAR, FAR]), ...ear, c.view.name === "behind" ? 1 : 0, back, right, up,
  ]
  const parameters = w.files.game.rendering?.parameters
  if (parameters) {
    const values = w.s.shaderValues
    for (const name of w.shaderNames) film.push(values && Object.hasOwn(values, name) ? values[name]! : parameters[name]!)
  }
  for (const [name, camera] of Object.entries(w.files.game.rendering?.captures ?? {}))
    film.push(...w.s.captureViews?.[name] ?? cameraValues(camera))
  host.film(film)
  c.jumps = false
}

/** Sets the view that the place begins with. */
export function beginCamera(w: World): void {
  const c = w.s.camera
  c.view = first(w)
  c.given = JSON.stringify(c.view)
  c.turned = c.view.turn
  c.at = [...w.s.player.at]
  c.jumps = true
}

/** Keeps the camera of a state that goes on, unless the files ask for another view now. */
export function keepCamera(w: World): void { if (w.s.camera.given !== JSON.stringify(first(w))) beginCamera(w) }

/** Goes from where the camera is now to where it will be, or cuts there. */
export function turnFrom(w: World, seconds: number): void {
  const c = w.s.camera
  c.blend = seconds > 0 ? { from: { ...c.pose }, begun: c.time, seconds } : null
  if (seconds <= 0) c.jumps = true
}

/** `world.camera` for rules. */
export function cameraFace(w: World): object {
  const c = (): CameraState => w.s.camera
  const pixels = () => layoutSize(...w.size, ui.scale, w.files.game.uiScale).scale
  const projection = () => w.filming ?? (c().manual && value(c().zoom, c().time) === 1 ? c().manual! : c().pose)
  const seconds = (how: { seconds?: number } | undefined, usual: number): number => Math.max(how?.seconds ?? usual, 0)
  return Object.freeze({
    frame(pose: { eye: V3; turn: number; down: number; roll?: number; fov: number } | null) {
      const camera = c()
      if (pose && (![...pose.eye, pose.turn, pose.down, pose.roll ?? 0, pose.fov].every(Number.isFinite) || !(pose.fov > 0 && pose.fov < 180) || Math.abs(pose.down) >= 90)) {
        throw new Refusal("camera.frame needs finite angles with down between -90 and 90 and fov between 0 and 180 degrees")
      }
      if (!!camera.manual !== !!pose) camera.jumps = true
      camera.blend = null
      if (!pose) delete camera.manual
      else camera.manual = { eye: [...pose.eye], yaw: pose.turn * RADIANS, pitch: -pose.down * RADIANS, roll: (pose.roll ?? 0) * RADIANS, fov: pose.fov * RADIANS }
    },
    project(point: V3) {
      if (!point.every(Number.isFinite)) throw new Refusal("camera.project needs a finite point")
      const p = shownAt(w, point, projection()), s = pixels()
      return p && [p[0] / s, p[1] / s]
    },
    ray(x: number, y: number) {
      if (!Number.isFinite(x) || !Number.isFinite(y)) throw new Refusal("camera.ray needs two finite coordinates")
      const s = pixels()
      return rayThrough(w, x * s, y * s, projection())
    },
    get view() { return c().view.name },
    get turn() { return c().view.turn },
    get down() { return c().view.down },
    get far() { return c().view.far },
    get at() { return [...c().pose.eye] },
    get input() { return w.orbitInput && { ...w.orbitInput } },
    show(name: ViewName, how: { seconds?: number; far?: number; turn?: number; down?: number; fov?: number; at?: any } = {}) {
      const { seconds: _, at, ...more } = how
      const h = w.files.game.player ?? {}
      const next = viewOf(name, h, name === (h.view ?? "eyes"), more)
      if (at !== undefined) {
        if (name === "eyes" || name === "behind" || name === "fixed") throw new Refusal(`the view "${name}" has no \`at\``, { valid: ["above", "angle", "side"], example: 'world.camera.show("angle", { at: "lamp", far: 3 })' })
        w.middle(at)
        next.on = w.meant(at)?.name ?? (typeof at === "string" ? at : [...at] as V3)
      }
      if (name === "fixed" && !Object.keys(w.def.cameras ?? {}).length) throw new Refusal(`the place ${w.s.place} has no fixed cameras`, { example: 'cameras: { hall: { look: "player", from: "hall.north", up: 2.4 } }' })
      delete c().manual
      turnFrom(w, seconds(how, 1))
      Object.assign(c(), { view: next, turned: next.turn, at: [...w.s.player.at], wheel: 1, lane: null })
      if (name !== "eyes" && name !== "behind") w.s.player.pitch = 0
    },
    orbit(turn: number, up = 0, frame?: { far: number; height: number; right?: number }) {
      if (!looksOn(w) || c().view.name === "fixed") throw new Refusal(`the view "${c().view.name}" does not go around anything`, { valid: ["above", "angle", "side"], example: 'world.camera.show("angle", { at: "lamp", far: 3 })' })
      const v = c().view
      if (frame && (v.name !== "angle" || isBodiless(w) || v.on !== undefined || !(frame.far > 0))) throw new Refusal("An orbit with a height needs an angle view of the player and a positive distance")
      c().view = { ...v, ...(frame && { far: frame.far, height: frame.height, right: frame.right ?? 0 }), turn: v.turn + turn, down: clamp(v.down + up, -STEEPEST, STEEPEST) }
      c().turned += turn
    },
    zoom(times: number, how?: { seconds?: number }) { if (!(times > 0)) throw new Refusal("a zoom is above 0: 2 shows things twice as large, and 1 ends it", { example: "world.camera.zoom(2, { seconds: 0.5 })" }); c().zoom = glide(c().zoom, times, seconds(how, 0.5), c().time) },
    shake(much = 1, how?: { seconds?: number }) { c().shake = { much: clamp(much, 0, 5), begun: c().time, seconds: Math.max(seconds(how, 0.5), 0.05) } },
    focus(what: any, how?: { seconds?: number; blur?: number }) {
      if (what === null) { c().blur = glide(c().blur, 0, seconds(how, 0.5), c().time); return }
      w.middle(what)
      c().focus = w.meant(what)?.name ?? (typeof what === "string" ? what : [...what] as V3)
      c().blur = glide(c().blur, clamp(how?.blur ?? 1, 0, 1), seconds(how, 0.5), c().time)
    },
    fade(color: string | null, how?: { seconds?: number }) { const { fade, time } = c(); c().fade = { ...glide(fade, color === null ? 0 : 1, seconds(how, 1), time), color: color ?? fade.color } },
    bars(on: boolean, how?: { seconds?: number }) { c().bars = glide(c().bars, on ? 1 : 0, seconds(how, 0.6), c().time) },
  })
}
/** Slow motion and back. */
export function setPace(w: World, times: number, how?: { seconds?: number }): void {
  if (!(times >= 0.05 && times <= 4)) throw new Refusal(`the world can go from 0.05 to 4 times as fast, and not ${times}`, { example: "world.speed(0.3, { seconds: 0.2 })" })
  const c = w.s.camera
  c.pace = glide(c.pace, times, Math.max(how?.seconds ?? 0.3, 0), c.time)
}
/** How dark the picture is and how far the bars are in, from 0 to 1. */
export const covers = (w: World): { fade: number; color: string; bars: number } => { const c = w.s.camera; return { fade: value(c.fade, c.time), color: c.fade.color, bars: value(c.bars, c.time) } }
