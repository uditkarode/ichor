/** How people carry their whole body until a rule tells otherwise, and the movements of clips that the game brings itself. The engine's
 * side is in pkg/people/stances.blood. */
import type { Files } from "./defs.js"
import { Refusal } from "./refusal.js"
import type { V3 } from "./host.js"
import { GESTURES, pointOf } from "./moves.js"
import { host } from "./host.js"
import type { PersonState, World } from "./world.js"
import { mix } from "./vec.js"

export interface StanceState {
  name: string
  begun: number
  /** The point that they aim at, or the name of what it follows. */
  to: V3 | null
  about: string | null
}

/** A clip in assets/clips of a game. `way` is how the body goes on in it for those who take it as a stance. */
export interface ClipFacts { seconds: number; loops: boolean; speed: number; way?: string }

/** For each stance the most meters a second that someone gets on with it, how high the eyes are of the player who is in it, as a part of how high
 * they are when they stand, and what it is. */
export const STANCES: Record<string, { most: number; eyes?: number; about: string }> = {
  block: { most: 1.4, about: "forearms before the face" },
  crouch: { most: 0.9, eyes: 1 / 1.64, about: "down on one knee, and low when they walk" },
  crawl: { most: 0.55, eyes: 0.45 / 1.64, about: "flat on the ground, on elbows and knees" },
  climb: { most: 0.7, about: "on a ladder 0.35 m before them. The arms and legs go on as far as they move up or down" },
  swim: { most: 1.1, eyes: 1.15 / 1.64, about: "breaststroke, and upright with moving arms while they stay. Their hips are 0.92 m above their place. Whoever is in deep water swims without it, too" },
  push: { most: 0.6, about: "leaning into something heavy 0.9 m before them, with both hands 1.13 m high" },
  drive: { most: 0, eyes: 0.76 / 1.64, about: "sitting with both hands on a wheel 0.33 m before them and 0.5 m above the seat. Their place is the top of the seat" },
  ride: { most: 0, eyes: 0.78 / 1.64, about: "astride with reins in the hands. Their place is the top of the saddle" },
}

/** The names of the stances, and of the clips of the game that say the way of one. */
export const stancesOf = (files: Files): string[] => [...Object.keys(STANCES), ...[...files.clips].flatMap(([name, c]) => (c.way ? [name] : []))]
export const isStance = (w: World, name: string): boolean => name in STANCES || !!w.files.clips.get(name)?.way
export const stanceNames = (w: World): string[] => stancesOf(w.files)
export const isGesture = (w: World, name: string): boolean => name in GESTURES || w.files.clips.has(name)
export const gestureNames = (w: World): string[] => [...Object.keys(GESTURES), ...w.files.clips.keys()]
export const secondsOf = (w: World, gesture: string): number => GESTURES[gesture] ?? w.files.clips.get(gesture)?.seconds ?? 1

/** The most meters a second that someone gets on with as they are. */
export const mostOf = (p: PersonState): number => (p.stance ? STANCES[p.stance.name]?.most : null) ?? Infinity

/** Tells the engine who is in which stance, in the list of what people do. */
export function showStance(w: World, p: PersonState, who: number, names: string[], numbers: number[]): void {
  if (!p.stance) return
  const to = pointOf(w, p.stance)
  names.push(`stance.${p.stance.name}`)
  numbers.push(who, w.s.time - p.stance.begun, 0, 0, -1, to ? 1 : 0, ...(to ?? [0, 0, 0]))
}

/** The way of someone who pulls up on an edge, from the place where they hang to the one where they stand: the part of the time, meters
 * up and meters ahead. tools/moves.py takes it out of the clip and prints it. */
const PULL_UP = [
  [0, -1.978, -0.327], [0.071, -1.771, -0.335], [0.143, -1.384, -0.368], [0.214, -1.122, -0.359], [0.286, -0.992, -0.319], [0.357, -0.823, -0.284], [0.429, -0.652, -0.236],
  [0.5, -0.611, -0.14], [0.571, -0.514, -0.05], [0.643, -0.248, -0.011], [0.714, -0.06, 0], [0.786, 0, 0], [1, 0, 0],
] as const
/** Where someone is who pulls up on an edge for `seconds`, beside where they stand on it in the end: meters up and meters ahead, both
 * below zero until they are there. Whoever moves them along this way has their hands stay on the edge, which is as high as that place. */
export function pullUpAt(seconds: number): { up: number; ahead: number } {
  const part = Math.min(Math.max(seconds / GESTURES["pull_up"]!, 0), 1)
  const i = Math.max(PULL_UP.findIndex(p => p[0] >= part), 1)
  const [a, b] = [PULL_UP[i - 1]!, PULL_UP[i]!]
  const t = (part - a[0]) / (b[0] - a[0])
  return { up: mix(a[1], b[1], t), ahead: mix(a[2], b[2], t) }
}

/** The clips in assets/clips of the game, as the engine read them. */
export function readClips(): Map<string, ClipFacts> {
  return new Map(Object.entries(clipsThere()).flatMap(([name, c]) => ("why" in c ? [] : [[name, c] as const])))
}
const clipsThere = (): Record<string, ClipFacts | { why: string }> => (JSON.parse(host.library() || "{}") as { clips?: Record<string, ClipFacts | { why: string }> }).clips ?? {}
/** What is wrong with the files of the others. */
export const wrongClips = (): Refusal[] => Object.entries(clipsThere()).flatMap(([name, c]) => ("why" in c ? [new Refusal(c.why, { at: `assets/clips/${name}.gltf` })] : []))
