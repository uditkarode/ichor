/**
 * Cutscenes: shots one after another, each with a camera, what is said and what happens. The world goes on as it does in play, so that
 * one that is skipped only runs faster and unseen, and leaves the same world behind.
 */
import { framed, frontOf, LENS, mixed, turnFrom, wasPut } from "./camera.js"
import type { CameraDef, Framed, Pose } from "./camera.js"
import type { CutsceneDef, ShotDef } from "./defs.js"
import { host } from "./host.js"
import type { V3 } from "./host.js"
import { Refusal, unknown } from "./refusal.js"
import { add, ahead, clamp, distance, flat, headingTo, RADIANS, scale } from "./vec.js"
import type { World } from "./world.js"

export interface CutsceneState {
  name: string
  /** Which shot shows, from 0 on, and since when. */
  shot: number
  begun: number
  /** The fronts of what its two cameras look at, as they were then, and where a camera stands that does not follow. */
  fronts: [number, number]
  from: Pose | null
  to: Pose | null
  /** How many of its lines were said, and until when the last one lasts. */
  said: number
  quiet: number
  skipping: boolean
}
/** What is wrong with a camera, for `try`. */
export interface Unframed { cutscene: string; shot: number; why: string; valid?: string[]; example: string }

/** Seconds of a shot that says nothing about its length, and the longest wait for `until`. */
const SHOT = 3
const WAITS = 10
/** Seconds that a line shows: some to begin with, and more for each letter. */
export const reads = (text: string): number => 1.3 + text.length * 0.058
/** The least part of the way to a camera that has to be free. */
const FREE = 0.6
/** Ticks between two looks at where a camera is that moves. */
const LOOKS = 12
const ease = (t: number): number => t * t * (3 - 2 * t)

export type Line = readonly [who: string | null, text: string]
export const linesOf = (x: Line | readonly Line[] | undefined): readonly Line[] => !x ? [] : x.length === 2 && (x[0] === null || typeof x[0] === "string") ? [x as Line] : x as readonly Line[]

const defOf = (w: World, name: string): CutsceneDef => { const d = w.files.cutscenes.get(name); if (!d) throw unknown("cutscene", name, [...w.files.cutscenes.keys()]); return d }
/** How long a shot is, as far as that is known before it is over. */
export const lengthOf = (d: ShotDef): number => d.seconds ?? Math.max(linesOf(d.says).reduce((sum, l) => sum + reads(l[1]), 0) + 0.4, d.until ? 0 : SHOT)

export function play(w: World, name: string): void {
  const def = defOf(w, name)
  if (def.place !== w.s.place) throw new Refusal(`the cutscene ${name} is about the place ${def.place}, and this is ${w.s.place}`, { example: `place: "${w.s.place}"` })
  if (!def.shots.length) throw new Refusal(`the cutscene ${name} has no shots`, { example: 'shots: [{ camera: { look: "player", size: "body" }, seconds: 3 }]' })
  w.s.cutscene = { name, shot: -1, begun: w.s.time, fronts: [0, 0], from: null, to: null, said: 0, quiet: 0, skipping: false }
  w.s.going = null
  w.played.add(name)
  w.story.add(w.s.time, `cutscene ${name}`, `the cutscene ${name} begins`)
  next(w)
}

/** Begins the next shot, or ends the cutscene after the last one. */
function next(w: World): void {
  const c = w.s.cutscene!
  const def = defOf(w, c.name)
  const shot = def.shots[++c.shot]
  if (!shot) return end(w, def)
  Object.assign(c, { begun: w.s.time, said: 0, quiet: w.s.time })
  if (shot.do) w.call(`${c.name}.do`, shot.do, {})
  // What it does may end it.
  if (w.s.cutscene !== c || w.s.next) return
  c.fronts = [frontOf(w, shot.camera), shot.to ? frontOf(w, shot.to) : 0]
  const from = framed(w, shot.camera, c.fronts[0])
  judge(w, shot.camera, from)
  c.from = from.pose
  c.to = null
  if (shot.to) { const to = framed(w, shot.to, c.fronts[1]); judge(w, shot.to, to); c.to = to.pose }
  if (shot.blend) turnFrom(w, shot.blend)
  else { w.s.camera.blend = null; w.s.camera.jumps = true }
}
function end(w: World, def: CutsceneDef): void {
  const { name } = w.s.cutscene!
  w.s.cutscene = null
  w.filming = null
  // Back to the player: a way there when nothing is on it, or else a cut.
  const back = def.back ?? 1
  turnFrom(w, back > 0 && !host.ray(w.s.camera.pose.eye, w.eyes(w.s.player)) ? back : 0)
  w.story.add(w.s.time, `cutscene ${name}`, `the cutscene ${name} ends`)
  if (def.end) w.call(`${name}.end`, def.end, {})
}

/** Lets the cutscene go on with the tick that the world just did. */
export function roll(w: World): void {
  const c = w.s.cutscene
  if (!c) return
  const def = defOf(w, c.name)
  const shot = def.shots[c.shot]
  if (!shot) return end(w, def)
  const since = w.s.time - c.begun
  const lines = linesOf(shot.says)
  if (c.said < lines.length && w.s.time >= c.quiet) {
    const [who, text] = lines[c.said++]!
    c.quiet = w.s.time + reads(text)
    if (who !== null) w.faceOf(who).say(text, { seconds: reads(text) - 0.1 })
  }
  const waits = shot.until !== undefined && w.call(`${c.name}.until`, shot.until, {}) !== true
  if (w.s.cutscene !== c) return
  const late = since >= (shot.within ?? WAITS)
  if (waits && late) w.unframed.push({ cutscene: c.name, shot: c.shot + 1, why: `what it waits for with \`until\` does not happen within ${shot.within ?? WAITS} seconds`, example: "within: 20" })
  if (since >= lengthOf(shot) && c.said >= lines.length && w.s.time >= c.quiet && (!waits || late)) next(w)
}

/** Where the camera of the shot is now. */
export function filmed(w: World): Pose | null {
  const c = w.s.cutscene
  const shot = c && defOf(w, c.name).shots[c.shot]
  if (!c || !shot || !c.from) return null
  const at = (d: CameraDef, was: Pose, front: number): Pose => {
    const now = framed(w, d, front)
    if (d.follow) { if (wasPut(w, d)) w.s.camera.jumps = true; return now.pose }
    // A camera that stands still turns with what it looks at.
    const turned = distance(was.eye, now.pose.eye) < 0.01 ? now.pose : { ...was, yaw: headingTo(was.eye, now.at), pitch: Math.atan2(now.at[1] - was.eye[1], flat(was.eye, now.at)) }
    return turned
  }
  const from = at(shot.camera, c.from, c.fronts[0])
  const pose = shot.to && c.to ? mixed(from, at(shot.to, c.to, c.fronts[1]), ease(clamp((w.s.time - c.begun) / lengthOf(shot), 0, 1))) : from
  if (w.s.tick % LOOKS === 0 && !w.unframed.some(u => u.cutscene === c.name && u.shot === c.shot + 1)) {
    const why = shot.to && inside(w, pose.eye)
    if (why) complain(w, `the camera goes through ${why} on its way`, "a `to` with a free way from `camera`, or two shots")
    const who = why ? undefined : bumped(w, pose.eye)
    if (who) complain(w, `${who} walks into the camera`, "follow: true")
  }
  return pose
}

const complain = (w: World, why: string, example: string, valid?: string[]): void => {
  const c = w.s.cutscene!
  if (!w.unframed.some(u => u.cutscene === c.name && u.shot === c.shot + 1 && u.why.slice(0, 24) === why.slice(0, 24))) w.unframed.push({ cutscene: c.name, shot: c.shot + 1, why, ...(valid?.length ? { valid } : {}), example })
}
/** What a camera at this point is inside of. */
function inside(w: World, eye: V3): string | null {
  const [hit] = host.overlaps({ at: eye, half: [LENS * 0.6, LENS * 0.6, LENS * 0.6], turn: 0 })
  return hit === undefined ? null : hit < 0 ? "a wall" : w.slots[hit]?.name ?? "something"
}
/** Checks that a camera has room, and that what it looks at can be seen. */
function judge(w: World, d: CameraDef, f: Framed): void {
  const about = f.name ?? "what it looks at"
  const past = f.name ? w.numberOf(f.name) : -1
  if (f.free < FREE) {
    const base = frontOf(w, d)
    const free = d.over === undefined ? [0, 30, 60, 90, 120, 150, 180, -150, -120, -90, -60, -30].filter(a => framed(w, { ...d, from: a }, base).free === 1).map(a => `from: ${a}`) : ['shoulder: "left"', 'shoulder: "right"'].filter(x => framed(w, { ...d, shoulder: x.includes("left") ? "left" : "right" }).free === 1)
    complain(w, d.over === undefined ? `there are ${(f.far * f.free).toFixed(1)} m of room for the camera at ${about}, and it needs ${f.far.toFixed(1)} m` : `there is no room for the camera behind the shoulder over which it looks at ${about}`, free[0] ?? 'size: "face"', free)
    return
  }
  const within = inside(w, f.pose.eye)
  if (within) return complain(w, `the camera is inside ${within}`, 'from: "hall.north"')
  const hit = host.ray(f.pose.eye, f.at, past)
  if (hit && hit.share < 0.97) complain(w, `${hit.thing >= 0 ? w.slots[hit.thing]!.name : "a wall"} is between the camera and ${about}`, "another `from`, or `up` to look over it")
  const near = bumped(w, f.pose.eye)
  if (near) complain(w, `the camera is inside ${near}`, "from: 60")
}
/** Who stands where the camera is. */
const bumped = (w: World, eye: V3): string | undefined =>
  [w.s.player, ...w.s.people].find(p => flat(p.at, eye) < 0.35 && eye[1] - p.at[1] < w.topOf(p) + 0.1 && eye[1] > p.at[1] && (p !== w.s.player || w.figure !== null))?.name

/** What shows of the lines: those that nobody in the place says. */
export function narrated(w: World): string | null {
  const c = w.s.cutscene
  const shot = c && defOf(w, c.name).shots[c.shot]
  const line = shot ? linesOf(shot.says)[c.said - 1] : undefined
  return line && line[0] === null && w.s.time < c!.quiet - 0.1 ? line[1] : null
}

/** What can be told of one that runs, for strips: the shot, the seconds since its begin, its length, and whether it moves. */
export function running(w: World): { shot: number; since: number; seconds: number; moves: boolean } | null {
  const c = w.s.cutscene
  const shot = c && defOf(w, c.name).shots[c.shot]
  return shot ? { shot: c.shot + 1, since: w.s.time - c.begun, seconds: lengthOf(shot), moves: shot.to !== undefined || shot.camera.follow === true } : null
}

/** The way that a camera of a dialogue looks: over the shoulder of who listens, or at who speaks when the player has no figure. */
export function facing(w: World, speaker: string, listener: string): Pose {
  const from = w.person(listener)!, to = w.person(speaker)!
  if (w.figure !== null) return framed(w, { look: speaker, over: listener, shoulder: listener === "player" ? "right" : "left" }).pose
  // The player's own eyes are the camera.
  const other = speaker === "player" ? from : to
  const eye = add(w.eyes(w.s.player), scale(ahead(headingTo(w.s.player.at, other.at)), Math.max(flat(w.s.player.at, other.at) - 1.5, 0)))
  const at = add(w.eyes(other), [0, -0.12, 0])
  return { eye, yaw: headingTo(eye, at), pitch: Math.atan2(at[1] - eye[1], flat(eye, at)), fov: 34 * RADIANS }
}

