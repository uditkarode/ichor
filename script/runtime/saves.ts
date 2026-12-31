/**
 * Saved games. One is a text with two lines: what a list of them shows, and all that the world needs to go on. The engine writes
 * them into files for whoever plays. Tests and bots keep theirs in memory, so they never meet those of a person.
 */
import type { Files } from "./defs.js"
import { host } from "./host.js"
import type { V3 } from "./host.js"
import { revived, saved } from "./kernels.js"
import { resting } from "./people.js"
import { Refusal, unknown } from "./refusal.js"
import type { PersonState, WorldState } from "./world.js"

/** The form of the files. A save with a higher number comes from a newer engine. */
const FORM = 1
interface Head { ichor: number; title: string; place: string; time: number }
/** What a list of saves tells about one. The engine adds when its file was written, and the picture that is beside it. */
export interface Listed { slot: string; place: string; time: number; when: string; picture: string | null; broken: string | null }
/** Whether everything is there as it was in the engine, for a place that is filled like `filled`. */
export const isExact = (k: Kept, filled: string): boolean => k.motion !== "" && k.filling === filled

/** What the engine tells about one: its first line, when its file was written, and the name of its picture. */
export interface Row { slot: string; head: string; when: string; picture: string | null }

/** All that has to be there again beside the state. */
export interface Kept {
  state: WorldState
  /**
   * Which filling of the place it is about. All loose things and who touches what are in `motion`, to the last bit, which only
   * fits the same one. It is empty for a save from a rule while someone plays: to write it takes as long as some frames.
   */
  filling: string
  motion: string
  /** Positions of cloth points in meters for things held by a person or another thing. */
  heldShapes?: Record<string, number[]>
  /** Things that are not where the place puts them any more, and the speeds of those that move, for a place that has other things now. */
  moved: string[]
  speeds: Record<string, { speed: V3; spin: V3 }>
  /** Sounds that characters hear in the next tick. */
  heard: unknown[]
}

export const AUTO = "auto"
export function checkSlot(slot: string): void { if (!/^[\w-]{1,40}$/.test(slot)) throw new Refusal(`"${slot}" can't be the name of a saved game. It has letters, digits, _ and -`, { example: 'world.save("before_the_door")' }) }

/** Whether a person plays, whose saves are files. */
let live = false
let memory = new Map<string, string>()
/** All saves, the last one first. The engine tells them when a place begins. */
let rows: Row[] = []
/** Pictures of saves that the screens can show. */
let there: ReadonlySet<string> = new Set()
export function picturesThere(names: readonly string[]): void { there = new Set(names) }
/** Begins with the saves of whoever plays, or with none for a test. */
export function useSaves(given: Row[] | null): void {
  if (given === null && !live) return
  live = given !== null
  memory = new Map()
  rows = given ?? []
}
/** Forgets the saves of the last test. */
export function noSaves(): void { live = false; memory = new Map(); rows = [] }

const parsed = <T>(text: string): T | null => { try { return JSON.parse(text) as T } catch { return null } }

/** Why a save can't be loaded, from what its first line says. */
function broken(head: Head | null, files: Files): string | null {
  if (!head || typeof head.place !== "string" || typeof head.ichor !== "number") return "the file is damaged"
  if (head.ichor > FORM) return "a newer version of the engine wrote it"
  if (!files.places.has(head.place)) return `this version of the game has no place ${head.place}`
  return null
}
export function list(files: Files): Listed[] {
  return rows.map(({ slot, head: text, when, picture }) => { const head = parsed<Head>(text); return { slot, place: head?.place ?? "", time: head?.time ?? 0, when, picture: picture !== null && there.has(picture) ? picture : null, broken: broken(head, files) } })
}

/** Writes the state of a world into a slot. */
export function write(slot: string, title: string, kept: Omit<Kept, "state">, state: WorldState): void {
  const head: Head = { ichor: FORM, title, place: state.place, time: state.time }
  const first = JSON.stringify(head), text = `${first}\n${JSON.stringify({ state: saved(state), ...kept })}`
  if (!live) memory.set(slot, text)
  const when = live ? host.save(slot, text) : ""
  if (when.startsWith("error: ")) throw new Refusal(`the game can't be saved: ${when.slice(7)}`)
  rows = [{ slot, head: first, when, picture: live ? `save:${slot}` : null }, ...rows.filter(r => r.slot !== slot)]
}

/** The text of a save that can be loaded. It says why when it can't. */
export function read(slot: string | null, files: Files): { place: string; text: string } {
  const known = list(files)
  const one = slot === null ? known[0] : known.find(s => s.slot === slot)
  if (!one) { if (slot === null || !known.length) throw new Refusal("there is no saved game", { example: "world.save()" }); throw unknown("saved game", slot, known.map(s => s.slot)) }
  if (one.broken !== null) throw new Refusal(`the saved game can't be loaded: ${one.broken}`)
  const text = live ? host.load(one.slot) : memory.get(one.slot)!, at = text.indexOf("\n")
  const kept = parsed<Kept>(text.slice(at + 1))
  if (!kept || !isWhole(kept)) throw new Refusal("the saved game can't be loaded: the file is damaged")
  return { place: one.place, text: text.slice(at + 1) }
}
const isWhole = (k: Kept): boolean => {
  const s = k.state as Partial<WorldState> | undefined
  return !!s && typeof s.time === "number" && !!s.shared && Array.isArray(s.things) && Array.isArray(s.people) && Array.isArray(s.timers) && !!s.player && Array.isArray(s.player.at) && Array.isArray(k.moved)
}
export const keptIn = (text: string): Kept => { const k = JSON.parse(text) as Kept; return { ...k, state: revived(k.state) } }

/** Lets people stand still whose task, seat or movement is about something that is not there. */
export function mended(p: PersonState, there: ReadonlySet<string>, now: number): void {
  const gone = (name: unknown): boolean => typeof name === "string" && !there.has(name)
  const { task } = p
  if (gone(task.who) || gone(task.what) || (task.name === "patrol" && !p.route.spots.length)) p.task = resting(now)
  else if (task.name === "patrol" && (task.step ?? 0) >= p.route.spots.length) task.step = 0
  if (p.act && (gone(p.act.thing) || gone(p.act.about))) p.act = null
  if (gone(p.aim?.who)) p.aim = null
  if (gone(p.seat)) { p.seat = null; p.posture = "stands" }
}
