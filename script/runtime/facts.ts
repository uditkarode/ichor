/**
 * What things are, as their kinds and their models say it: how a hand has them, what they weigh, where they stand. What a kind says goes
 * before what its model says. What a game needs and nobody says is refused with an example of how to say it.
 */
import type { Files, KindDef } from "./defs.js"
import type { V3 } from "./host.js"
import { Refusal, unknown } from "./refusal.js"

/** The sides of a model, left and right as seen from its front. */
export const SIDES = { top: [0, 1, 0], bottom: [0, -1, 0], front: [0, 0, -1], back: [0, 0, 1], left: [1, 0, 0], right: [-1, 0, 0] } as const satisfies Record<string, V3>
export type Side = keyof typeof SIDES

/** The ways to hold something, with an example of each. */
const GRIPS = {
  around: 'hold: { grip: "around", thumb: "top" }',
  flat: 'hold: { grip: "flat", thumb: "back" }',
  level: 'hold: { grip: "level" }',
  handle: 'hold: { grip: "handle", at: [0, 0.35, 0], thumb: "left" }',
  two_hands: 'hold: { grip: "two_hands", at: [0, 0.2, 0] }',
  ahead: 'hold: { grip: "ahead", at: [0, 0.02, 0.04] }',
  blade: 'hold: { grip: "blade", at: [0, 0.02, 0.3] }',
} as const
export type Grip = keyof typeof GRIPS
const WITH_THUMB: readonly Grip[] = ["around", "flat", "handle"]
const WITH_PLACE: readonly Grip[] = ["handle", "two_hands", "ahead", "blade"]
export interface Hold { grip: Grip; at?: V3; thumb?: Side; thick?: number; raised?: boolean }

/** The words of `Stuff.read` in pkg/sound/stuff.blood, in the order of `STUFFS` there. */
export const STUFFS = ["stone", "plaster", "brick", "wood", "glass", "metal", "fabric", "grass", "plastic", "ceramic", "rubber"] as const
export type Stuff = (typeof STUFFS)[number]

/** What models say about themselves and kinds can say in their place. */
export interface ThingFacts { hold?: Hold; rim?: number; weight?: number; made_of?: Stuff }

/** What is said about a thing of a kind while it has a model. */
export function told<K extends keyof ThingFacts>(files: Files, kind: KindDef, model: KindDef["model"], what: K): ThingFacts[K] | undefined {
  return kind[what] ?? (typeof model === "string" ? files.models.get(model)?.[what] : undefined)
}

/** How a hand has a thing. What is made to be aimed has its grip there. */
export const holdOf = (files: Files, kind: KindDef, model: KindDef["model"]): Hold | null => told(files, kind, model, "hold") ?? (kind.aim ? { grip: "ahead", at: kind.aim.grip } : null)

/** Whether a thing of a kind is in a hand while someone has it. What is worn elsewhere is not. */
const inHand = (k: KindDef): boolean => !k.worn || (typeof k.worn === "string" ? k.worn : k.worn.on) === "left_hand"
/** Refuses that someone takes what nobody says how to hold. */
export function needHold(files: Files, name: string, kind: KindDef, model: string): void {
  const bad = inHand(kind) ? wrongHold(name, holdOf(files, kind, model) ?? holdOf(files, kind, kind.model)) : null
  if (bad) throw bad
}

/** What is missing or wrong in how something is held. */
export function wrongHold(name: string, hold: Hold | null): Refusal | null {
  const at = `kinds/${name}`
  if (!hold) return new Refusal(`${name} goes into a hand, and neither its kind nor its model says how that has it: with \`hold\``, { at, valid: Object.values(GRIPS), example: GRIPS.around })
  const { grip } = hold
  if (!(grip in GRIPS)) return new Refusal(`there is no grip "${grip}" for the hold of ${name}`, { at, valid: Object.keys(GRIPS), example: GRIPS.around })
  if (WITH_PLACE.includes(grip) && !hold.at) return new Refusal(`the hold of ${name} lacks \`at\`, the point of the model that the hand has${grip === "two_hands" ? ", or that is between both hands" : ""}`, { at, example: GRIPS[grip] })
  if (WITH_THUMB.includes(grip) && !(hold.thumb && hold.thumb in SIDES)) return new Refusal(`the hold of ${name} lacks \`thumb\`, the side of it that is at the thumb`, { at, valid: Object.keys(SIDES), example: GRIPS[grip] })
  return null
}

/** What the kinds of a game need and nobody says. */
export function missingFacts(files: Files): Refusal[] {
  const out: Refusal[] = []
  for (const [folder, all] of [["kinds", files.kinds], ["assets", files.models]] as const) for (const [name, { made_of }] of all) if (made_of !== undefined && !STUFFS.includes(made_of)) out.push(unknown("material to be made of", made_of, STUFFS, { at: `${folder}/${name}` }))
  for (const [name, k] of files.kinds) {
    if ((k.body === "loose" || k.body === "flying") && told(files, k, k.model, "weight") === undefined) out.push(new Refusal(`${name} ${k.drives ? "drives" : k.body === "loose" ? "falls and can be pushed" : "flies"}, and neither its kind nor its model says how heavy it is: with \`weight\`, in kilograms`, { at: `kinds/${name}`, example: "weight: 2" }))
    if (k.carry && inHand(k)) { const bad = wrongHold(name, holdOf(files, k, k.model)); if (bad) out.push(bad) }
  }
  return out
}
