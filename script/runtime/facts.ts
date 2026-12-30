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
  flat: 'hold: { grip: "flat", thumb: "back", palm: "bottom" }',
  level: 'hold: { grip: "level" }',
  handle: 'hold: { grip: "handle", at: [0, 0.35, 0], thumb: "left" }',
  two_hands: 'hold: { grip: "two_hands", at: [0, 0.2, 0] }',
  ahead: 'hold: { grip: "ahead", at: [0, 0.02, 0.04], thumb: "front" }',
  blade: 'hold: { grip: "blade", at: [0, 0.02, 0.3] }',
} as const
export type Grip = keyof typeof GRIPS
/** The sides that can be at the thumb, for the grips that need to know. */
const ALL_SIDES = Object.keys(SIDES)
const AT_THUMB: { readonly [K in Grip]?: readonly string[] } = { around: ALL_SIDES, flat: ALL_SIDES, handle: ALL_SIDES, ahead: ["front", "top"] }
const WITH_PLACE: readonly Grip[] = ["handle", "two_hands", "ahead", "blade"]
export interface Hold { grip: Grip; at?: V3; thumb?: Side; palm?: Side; thick?: number; raised?: boolean }

/** The words of `Stuff.read` in pkg/sound/stuff.blood, in the order of `STUFFS` there. */
export const STUFFS = ["stone", "plaster", "brick", "wood", "glass", "metal", "fabric", "grass", "plastic", "ceramic", "rubber"] as const
export type Stuff = (typeof STUFFS)[number]

export const STANDS = ["floor", "wall", "ceiling", "rug"] as const
export type Stands = (typeof STANDS)[number]

/** What models say about themselves and kinds can say in their place. */
export interface ThingFacts { hold?: Hold; rim?: number; weight?: number; made_of?: Stuff; seat?: V3; handle?: V3; stands?: Stands; inside?: "room" | "way"; joins?: boolean }

/** What is said about a thing of a kind while it has a model. */
export function told<K extends keyof ThingFacts>(files: Files, kind: KindDef, model: KindDef["model"], what: K): ThingFacts[K] | undefined {
  return kind[what] ?? (typeof model === "string" ? files.models.get(model)?.[what] : undefined)
}

/** How a hand has a thing. What is made to be aimed has its grip there. */
export const holdOf = (files: Files, kind: KindDef, model: KindDef["model"]): Hold | null => told(files, kind, model, "hold") ?? (kind.aim ? { grip: "ahead", at: kind.aim.grip, thumb: "top" } : null)

/** Refuses that someone takes what nobody says how to hold. What is worn is in a hand, too, when someone takes it or gives it away. */
export function needHold(files: Files, name: string, kind: KindDef, model: string): void {
  const bad = wrongHold(name, holdOf(files, kind, model), kind.forms?.includes(model) ? model : null)
  if (bad) throw bad
}

/** What is missing or wrong in how something is held, with its own model or as another one of its `forms`. */
export function wrongHold(name: string, hold: Hold | null, form: string | null = null): Refusal | null {
  const at = `kinds/${name}`
  if (!hold) return new Refusal(`${name} goes into a hand${form ? ` as ${form}` : ""}, and neither its kind nor ${form ? "that" : "its"} model says how that has it: with \`hold\``, { at, valid: Object.values(GRIPS), example: GRIPS.around })
  const { grip } = hold
  if (!(grip in GRIPS)) return new Refusal(`there is no grip "${grip}" for the hold of ${name}`, { at, valid: Object.keys(GRIPS), example: GRIPS.around })
  if (WITH_PLACE.includes(grip) && !hold.at) return new Refusal(`the hold of ${name} lacks \`at\`, the point of the model that the hand has${grip === "two_hands" ? ", or that is between both hands" : ""}`, { at, example: GRIPS[grip] })
  const sides = AT_THUMB[grip]
  if (sides && !sides.includes(hold.thumb ?? "")) return new Refusal(`the hold of ${name} ${hold.thumb === undefined ? "lacks `thumb`" : `says thumb: "${hold.thumb}"`}, the side of it that is at the thumb${grip === "ahead" ? ': "front" when the fingers go around what looks ahead, as around a flashlight, and "top" when they go around a grip below it, as that of a drill' : ""}`, { at, valid: sides, example: GRIPS[grip] })
  if (grip !== "flat") return null
  // The edge at the thumb is no side that lies on the palm, nor is the one across from it.
  const flat = ALL_SIDES.filter(s => SIDES[s as Side].every((x, i) => !x || !SIDES[hold.thumb!][i]))
  if (!flat.includes(hold.palm ?? "")) return new Refusal(`the hold of ${name} ${hold.palm === undefined ? "lacks `palm`" : `says palm: "${hold.palm}" with thumb: "${hold.thumb}"`}, the side of it that lies on the palm`, { at, valid: flat, example: GRIPS.flat })
  return null
}

/** The seat of a thing that someone sits down on. */
export function needSeat(files: Files, name: string, kind: KindDef, model: string): V3 {
  const seat = told(files, kind, model, "seat")
  if (seat) return seat
  throw new Refusal(`nobody can sit on ${name}, because neither its kind nor its model says where: with \`seat\`, the middle of the top of its seat`, { at: `kinds/${name}`, example: "seat: [0, 0.45, 0]" })
}

/** Completes kinds with what their models say: what nobody runs into, and how something is climbed. */
export function takeFacts(files: Files): Refusal[] {
  const out: Refusal[] = []
  for (const [name, k] of files.kinds) {
    const own = typeof k.model === "string" ? files.models.get(k.model) : undefined
    k.body ??= own?.body ?? "still"
    if (k.climb !== true) continue
    if (own?.climb) k.climb = own.climb
    else out.push(new Refusal(`${name} is climbed, and neither its kind nor its model says how: as a ladder from two sides, or as a rope from all around`, { at: `kinds/${name}`, valid: ['climb: "ladder"', 'climb: "rope"'], example: 'climb: "ladder"' }))
  }
  return out
}

/** What the kinds of a game need and nobody says. */
export function missingFacts(files: Files): Refusal[] {
  const out: Refusal[] = []
  for (const [folder, all] of [["kinds", files.kinds], ["assets", files.models]] as const) for (const [name, { made_of }] of all) if (made_of !== undefined && !STUFFS.includes(made_of)) out.push(unknown("material to be made of", made_of, STUFFS, { at: `${folder}/${name}` }))
  for (const [name, k] of files.kinds) {
    if ((k.body === "loose" || k.body === "flying") && told(files, k, k.model, "weight") === undefined) out.push(new Refusal(`${name} ${k.drives ? "drives" : k.body === "loose" ? "falls and can be pushed" : "flies"}, and neither its kind nor its model says how heavy it is: with \`weight\`, in kilograms`, { at: `kinds/${name}`, example: "weight: 2" }))
    const own = typeof k.model === "string" ? files.models.get(k.model) : undefined
    if (own?.hinge && own.hinge !== "middle" && k.on?.["use"] && !told(files, k, k.model, "handle")) out.push(new Refusal(`${name} turns on its hinge when someone uses it, and neither its kind nor its model says where a hand has it: with \`handle\``, { at: `kinds/${name}`, example: `handle: [${own.hinge === "left" ? -Math.round((own.size[0] / 2 - 0.07) * 100) / 100 : Math.round((own.size[0] / 2 - 0.07) * 100) / 100}, ${Math.round(Math.min(1, own.size[1] / 2) * 100) / 100}, ${-Math.round((own.size[2] / 2 + 0.04) * 100) / 100}]` }))
    if (!k.carry) continue
    const bad = wrongHold(name, holdOf(files, k, k.model))
    if (bad) out.push(bad)
    // What the kind says holds for all of them.
    else if (!k.hold) for (const form of k.forms ?? []) { const odd = wrongHold(name, holdOf(files, k, form), form); if (odd) out.push(odd) }
  }
  return out
}
