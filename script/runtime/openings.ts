/** Doorways, windows and roofs of rooms, as a game tells them, and where windows with a size go. */
import { freeSpans, meters, nearestFirst, SIDES } from "./flat.js"
import type { Side, Span } from "./flat.js"
import { Refusal, unknown } from "./refusal.js"

export interface DoorwayFacts { readonly to: string; readonly side?: string; readonly shift?: number; readonly wide?: number; readonly high?: number }
export interface WindowFacts { readonly side: string; readonly wide?: number; readonly high?: number; readonly low?: number; readonly shift?: number }
export interface RoofFacts { readonly is: string; readonly of?: string; readonly pitch?: number; readonly eaves?: number }
type OneOrMore<T> = T | readonly T[]
export interface OpeningFacts {
  readonly door_to?: OneOrMore<string | DoorwayFacts>
  readonly windows?: readonly (string | WindowFacts)[]
  readonly roof?: string | RoofFacts
}

export const FRAME = 0.06
export const DOOR = { wide: 0.9, high: 2.1 } as const
export const WINDOW = { wide: 1.2, low: 0.9, high: 1.2 } as const
/** Meters of glass between two bars of a wide window. */
const PANE = 1.35
/** Wall between an opening and a corner of the room, and between two openings. */
const EDGE = 0.15
const APART = 0.15
const ROOFS = ["flat", "gable", "hip"] as const
/** Degrees that a roof leans, and how far it sticks out over the walls. */
const PITCH = 35
const EAVES = 0.35

/** What a doorway takes of a wall, from its middle to either side. */
export const holeOf = (d: { readonly wide?: number }): number => (d.wide ?? DOOR.wide) / 2 + FRAME
export const doorwaysTold = (a: OpeningFacts): readonly DoorwayFacts[] => {
  const all = a.door_to === undefined ? [] : Array.isArray(a.door_to) ? a.door_to as readonly (string | DoorwayFacts)[] : [a.door_to as string | DoorwayFacts]
  return all.map(d => typeof d === "string" ? { to: d } : d)
}

/** A window with a size of its own in a wall of a room: its middle along that, from the middle of the wall. */
export interface Pane { readonly side: Side; readonly at: number; readonly wide: number; readonly low: number; readonly high: number }
/** The panes of glass beside each other in a window. */
export const panesIn = (wide: number): number => Math.max(Math.ceil(wide / PANE - 0.01), 1)

const isSide = (s: string | undefined): s is Side => (SIDES as readonly string[]).includes(s ?? "")
const isAlong = (s: Side): boolean => s === "north" || s === "south"

/** Reads the doorways and windows of a room with half sizes `hu` and `hv`. What is wrong with them goes to `refused`. */
export function readOpenings(name: string, a: OpeningFacts, hu: number, hv: number, tall: number, refused: Refusal[]): { doors: DoorwayFacts[]; panes: Pane[] } {
  const at = `areas.${name}`, half = (s: Side): number => isAlong(s) ? hu : hv, doors: DoorwayFacts[] = [], panes: Pane[] = []
  for (const d of doorwaysTold(a)) {
    const long = 2 * (isSide(d.side) ? half(d.side) : Math.max(hu, hv)) - 2 * FRAME - 0.04, wide = d.wide ?? DOOR.wide, high = d.high ?? DOOR.high, example = `door_to: { to: "${d.to}", wide: ${Math.min(1.6, Math.floor(long * 10) / 10)}, high: 2.2 }`
    if (d.side !== undefined && !isSide(d.side)) { refused.push(unknown("side", d.side, SIDES, { at, example: `door_to: { to: "${d.to}", side: "south" }` })); continue }
    if (doors.some(o => o.to === d.to)) { refused.push(new Refusal(`${name} has a doorway to ${d.to} already, and there is one for each area. A zone at the other side is an area to lead to`, { at, example })); continue }
    if (!(wide >= 0.6 && wide <= long)) { refused.push(new Refusal(`a doorway of ${name} can't be ${meters(wide)} wide: from 0.6 m to ${meters(long)} is possible there`, { at, example })); continue }
    if (!(high >= 1.2 && high <= tall - 0.1)) { refused.push(new Refusal(`a doorway of ${name} can't be ${meters(high)} high: from 1.2 m to ${meters(tall - 0.1)} is possible, since the room is ${meters(tall)} high`, { at, example })); continue }
    doors.push(d)
  }
  for (const w of a.windows ?? []) {
    if (typeof w === "string") continue
    const wide = w.wide ?? WINDOW.wide, low = w.low ?? WINDOW.low, high = w.high ?? Math.min(WINDOW.high, tall - low - 0.3)
    if (!isSide(w.side)) { refused.push(unknown("side", w.side, SIDES, { at, example: "windows: [{ side: \"south\", wide: 3, high: 2, low: 0.4 }]" })); continue }
    const h = half(w.side), most = 2 * (h - EDGE), example = `windows: [{ side: "${w.side}", wide: ${Math.min(3, Math.floor(most * 10) / 10)}, high: ${Math.min(2, Math.floor((tall - 0.6) * 10) / 10)}, low: 0.4 }]`
    if (!(wide >= 0.3 && wide <= most)) { refused.push(new Refusal(`a window of ${name} can't be ${meters(wide)} wide: from 0.3 m to ${meters(most)} is possible in the ${w.side} wall`, { at, example })); continue }
    if (!(low >= 0.05 && high >= 0.2 && low + high <= tall - 0.1)) { refused.push(new Refusal(`a window of ${name} can't go from ${meters(low)} to ${meters(low + high)} above the floor: from 0.05 m to ${meters(tall - 0.1)} is possible, since the room is ${meters(tall)} high`, { at, example })); continue }
    // Without a word about it, a window is in the middle of its wall, or so far from there that the doorway beside it fits.
    const need = Math.max(0, ...doors.filter(d => d.side === undefined || d.side === w.side).map(d => 2 * holeOf(d) + APART + EDGE)), limit = h - EDGE - wide / 2
    const free = freeSpans(-limit, limit, panes.filter(p => p.side === w.side).map((p): Span => { const far = (p.wide + wide) / 2 + APART; return [p.at - far, p.at + far] }))
    const place = nearestFirst(free, w.shift ?? Math.max(Math.min(0, h - wide / 2 - need), -limit), 0.05)[0]
    if (place === undefined || w.shift !== undefined && Math.abs(place - w.shift) > 0.005) {
      const spans = free.map(([p, q]) => q - p < 0.02 ? String(Math.round(p * 100) / 100) : `${Math.round(p * 100) / 100} to ${Math.round(q * 100) / 100}`)
      refused.push(new Refusal(`a window of ${meters(wide)} does not fit into the ${w.side} wall of ${name}${w.shift === undefined ? "" : ` with a shift of ${meters(w.shift)}`}, which is ${meters(2 * h)} long`, { at, valid: spans.map(s => `shift: ${s}`), example }))
      continue
    }
    panes.push({ side: w.side, at: place, wide, low, high })
  }
  return { doors, panes }
}

/** The roof of a room, or nothing for the plain slab that every room has above it. */
export function readRoof(name: string, a: OpeningFacts, materials: readonly string[], refused: Refusal[]): { is: "flat" | "gable" | "hip"; of: string | null; pitch: number; eaves: number } | null {
  if (a.roof === undefined || a.roof === "flat") return null
  const r: RoofFacts = typeof a.roof === "string" ? { is: a.roof } : a.roof, at = `areas.${name}`, example = 'roof: { is: "gable", of: "#7a3b2a", pitch: 40, eaves: 0.4 }'
  const is = ROOFS.find(x => x === r.is), pitch = r.pitch ?? PITCH, eaves = r.eaves ?? (r.is === "flat" ? 0.2 : EAVES)
  if (!is) { refused.push(unknown("roof", r.is, ROOFS, { at, example })); return null }
  if (r.of !== undefined && !/^#[0-9a-fA-F]{6}$/.test(r.of) && !materials.includes(r.of)) { refused.push(unknown("material", r.of, materials, { at, example })); return null }
  if (!(pitch >= 5 && pitch <= 65)) { refused.push(new Refusal(`a roof can't lean by ${pitch} degrees: from 5 to 65 is possible`, { at, example })); return null }
  if (!(eaves >= 0 && eaves <= 2)) { refused.push(new Refusal(`a roof can't stick out by ${meters(eaves)}: from 0 to 2 m is possible`, { at, example })); return null }
  return { is, of: r.of ?? null, pitch, eaves }
}
