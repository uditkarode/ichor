/**
 * What people do with their hands and their whole body, in numbers: how long each movement takes, and after how many seconds
 * the hand is where it goes to. The rules go by these, also in a test without a picture. The engine fits its clips to them.
 */
import { bodyOf } from "./animals.js"
import { moveCloth } from "./clothes.js"
import type { ClothCue } from "./clothes.js"
import type { V3 } from "./host.js"
import { holdOf, told } from "./facts.js"
import type { PersonState, ThingState, World } from "./world.js"
import { add, clamp, headingTo, mix, sub, turned, wrapped } from "./vec.js"

export interface ActState {
  cloth?: ClothCue[]
  name: string
  begun: number
  seconds: number
  touch: number
  /** Whether the hand got there and did what it was for. */
  reached: boolean
  /** The point that it is about, or the name of what it follows. */
  to: V3 | null
  about: string | null
  /** The thing that they reach for or have in their hand. */
  thing: string | null
  /** From the place before a chair to where they stand who sit down on it or get up. */
  aside: V3 | null
  /** Meters a second that someone gets who falls. */
  push?: V3
}

/** Movements that go to a place or a thing: their seconds, and the moment of the touch. */
const REACHES = {
  reach: [1.1, 0.5], take: [1.3, 0.6], put: [1.35, 0.65], give: [1.5, 0.65], throw: [1.5, 0.72], knock: [2.2, 0.87],
  sit: [2.2, 0], rise: [1.6, 0], fall: [1.8, 0], get_up: [2.7, 0],
} as const
/** The same for the player, who does not wait for their hand. */
const QUICK = { reach: [0.75, 0.28], take: [0.8, 0.3], put: [0.8, 0.3], give: [0.95, 0.38], throw: [1.0, 0.36] } as const
/** Seconds of what `act` does. */
export const GESTURES: Record<string, number> = {
  wave: 2.6, point: 2.2, hands_up: 4, startle: 1.3, nod: 1.3, shake_head: 1.6, shrug: 2.2, clap: 5, cheer: 4.8, laugh: 5.2, think: 8, yawn: 5.2,
  cough: 2.8, stretch: 5.9, drink: 7.2, dance: 22, phone: 10,
  punch: 1.21, kick: 1.3, swing: 1.62, slash: 1.88, hit: 0.64, pull_up: 3.46,
}
/** Seconds of a knock at which the knuckles strike. */
export const KNOCKS = [0.87, 1.13, 1.35]
/** Movements that go on to their end, whatever comes. */
export const WHOLE = new Set(["sit", "rise", "fall", "get_up", "pull_up"])
/** From the middle of a seat to where someone stands who sits down on it or got up. */
export const CHAIR_FRONT = 0.42

/** How much someone has to bend for something that is there, from 0 to 1. For `ANYBODY` that is less than 0.72 m above their feet. */
const lowness = (w: World, p: PersonState, at: V3): number => clamp((0.72 - (at[1] - p.at[1]) / w.sizeOf(p)) / 0.57, 0, 1)

/** A movement that begins now. What is near the ground takes longer. */
export function startAct(w: World, p: PersonState, name: string, more: { to?: V3 | null; about?: string | null; thing?: string | null; seconds?: number; touch?: number; aside?: V3 | null; cloth?: ActState["cloth"] } = {}): ActState {
  const quick = p === w.s.player && name in QUICK
  const [seconds, touch] = quick ? QUICK[name as keyof typeof QUICK] : name in REACHES ? REACHES[name as keyof typeof REACHES] : [GESTURES[name] ?? 1, 0]
  const longer = more.to && (name === "take" || name === "put" || name === "reach") ? 1 + (quick ? 0.4 : 0.85) * lowness(w, p, more.to) : 1
  const act: ActState = { name, begun: w.s.time, seconds: more.seconds ?? seconds * longer, touch: more.touch ?? touch * longer, reached: false, to: more.to ?? null, about: more.about ?? null, thing: more.thing ?? null, aside: more.aside ?? null }
  if (more.cloth?.length) {
    act.cloth = more.cloth
    moveCloth(w, p, act.cloth, act.begun)
  }
  return (p.act = act)
}
/** Whether the hand is there for the first time. */
export function touches(w: World, p: PersonState): boolean {
  const a = p.act
  if (!a || a.reached || w.s.time < a.begun + a.touch) return false
  a.reached = true
  return true
}
/** Whether a rule can move the hands of someone to a place: those of a player, or of a character with nothing to do. What is
 * behind them is out of reach. */
const isFree = (w: World, p: PersonState, to: V3): boolean =>
  p.posture !== "lies" && !(p.act && WHOLE.has(p.act.name)) && (p === w.s.player || (p.task.name === "none" && !p.act))
  && Math.abs(wrapped(headingTo(p.at, to) - p.heading)) < 1.7
/** From here to there someone hands a thing over, and puts one down, in meters over the ground. */
const HANDS_OVER = 2.2
const PUTS = 1.4
/** Where something is that one hands to the other: between them, as high as the lower one has the hands, or as an animal has its mouth. */
export function between(w: World, a: PersonState, b: PersonState): V3 {
  const high = (p: PersonState): number => (bodyOf(w, p) ? w.eyes(p) : w.pointOn(p, 1.12))[1]
  return [(a.at[0] + b.at[0]) / 2, Math.min(high(a), high(b)), (a.at[2] + b.at[2]) / 2]
}
/** Moves the hands of two people when a rule gives the thing of one of them to the other. */
export function handOn(w: World, from: PersonState, to: PersonState, t: ThingState): void {
  if (from.act?.name === "give" || !isFree(w, from, to.at) || Math.hypot(from.at[0] - to.at[0], from.at[2] - to.at[2]) > HANDS_OVER) return
  const at = between(w, from, to)
  const { seconds, touch } = startAct(w, from, "give", { to: at, thing: t.name })
  if (isFree(w, to, from.at)) startAct(w, to, "take", { to: at, thing: t.name, seconds, touch })
}
/** Moves the hand of someone when a rule puts down what they have. */
export function layDown(w: World, p: PersonState, t: ThingState): void {
  if (p.act?.name !== "put" && isFree(w, p, t.at) && Math.hypot(p.at[0] - t.at[0], p.at[2] - t.at[2]) < PUTS) startAct(w, p, "put", { to: middleOf(w, t), thing: t.name })
}
/** Where the point is that a movement is about. */
export function pointOf(w: World, a: Pick<ActState, "to" | "about">): V3 | null {
  const x = a.about ? w.person(a.about) ?? w.thing(a.about) : null
  if (!x) return a.to
  return "home" in x ? middleOf(w, x) : add(w.eyes(x), [0, -0.25, 0])
}

export const middleOf = (w: World, t: ThingState): V3 => add(t.at, turned(t.turn, [0, w.map.sizeOf(t.model)[1] / 2, 0]))
/** Whether it takes both hands. */
export const isLarge = (w: World, t: ThingState): boolean => holdOf(w.files, w.kindOf(t), t.model)?.grip === "two_hands"
/** Where the hand of someone goes who uses a thing: to its handle, or to the nearest place of it. `high` is how far above the feet
 * `ANYBODY` would like it. With `anywhere` it goes past the handle, as that of someone who knocks. */
export function handle(w: World, p: PersonState, t: ThingState, high: number, anywhere = false): V3 {
  const [wide, tall, deep] = w.map.sizeOf(t.model)
  const back: [number, number, number, number] = [-t.turn[0], -t.turn[1], -t.turn[2], t.turn[3]]
  const own = turned(back, sub(w.pointOn(p, high), t.at))
  const said = anywhere ? undefined : told(w.files, w.kindOf(t), t.model, "handle"), hinge = w.modelOf(t)?.hinge ?? "middle"
  // A door has one on both of its sides.
  if (said) return add(t.at, turned(t.turn, [said[0], said[1], hinge !== "middle" && own[2] * said[2] < 0 ? -said[2] : said[2]]))
  const within = (x: number, half: number): number => clamp(x, -Math.max(half - 0.02, 0), Math.max(half - 0.02, 0))
  return add(t.at, turned(t.turn, [within(own[0], wide / 2), clamp(own[1], Math.min(0.02, tall / 2), Math.max(tall - 0.02, tall / 2)), clamp(own[2], -deep / 2, deep / 2)]))
}
/** Meters over the ground from the feet of someone to something there that their hand goes to. */
export const standOff = (w: World, p: PersonState, to: V3, half = 0): number => mix(0.5, 0.36, lowness(w, p, to)) * w.sizeOf(p) + half
