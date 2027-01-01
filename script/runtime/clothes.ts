/**
 * Clothes: which garments people wear, and which have to be ready for them.
 *
 * The rules only say who wears what. Working out how an outfit lies on a body takes seconds, so a game states all outfits that
 * someone comes to have on, and the engine has them ready. A garment can be a thing of the place, too, and then it is that same
 * cloth that someone wears.
 */
import { host } from "./host.js"
import { adjust, clothOf, fastenedIn, grip, isGarment, loosen, release } from "./cloth.js"
import type { GripDef } from "./cloth.js"
import type { Files, OutfitDef, WardrobeDef, WearDef } from "./defs.js"
import { Refusal, unknown } from "./refusal.js"
import type { Library } from "./library.js"
import type { PersonState, ThingState, World } from "./world.js"

/** What a garment file says about itself, or why it can't be read. Those with a higher `order` go over those with a lower one. `size` is how large its largest piece is, in meters across and up,
 * `grips` the names of the places that whoever holds it takes, and `fastenings` what can be opened and closed, with how much of it is closed at first. */
export interface GarmentFacts { title?: string; order?: number; fabric?: string; tucked?: boolean; takes_in?: boolean; size?: [number, number]; grips?: string[]; fastenings?: Record<string, { kind: string; closed: number }>; why?: string }

/** A garment that someone wears. Without a dye it has that of its file, and without `tucked` it hangs as its file says. `thing` is the thing that it is, and
 * `as_it_is` tells that it goes on as it lay when it was put on. `fastened` has what is open or closed other than its file says. */
export interface Worn { garment: string; dye?: string; tucked?: boolean; fastened?: Readonly<Record<string, number | boolean>>; thing?: string; as_it_is?: boolean }
/** All that someone wears, from the skin outwards, and whether a rule said so. Until then it is what their file says. */
export interface Clothes { worn: Worn[]; told?: boolean }

/** What the game says about a kind of character, or about the player, whose kind is "player". */
const defOf = (files: Files, kind: string): { figure?: string; wear?: readonly WearDef[]; wardrobe?: WardrobeDef } => (kind === "player" ? files.game.player : files.characters.get(kind)) ?? {}
const figureOf = (files: Files, kind: string): string => defOf(files, kind).figure ?? "none"
const fileOf = (kind: string): string => (kind === "player" ? "game.ts" : `kinds/${kind}.ts`)

const EXAMPLE = 'wear: ["jeans", { garment: "tee", dye: "#aa3333" }]'

/** Reads a list of clothes, sorted from those on the skin to those over all others. `figure` is the body that they go on. */
export function clothesIn(files: Files, list: readonly WearDef[], figure: string, at?: string): Worn[] {
  const more = { ...(at ? { at } : {}), example: EXAMPLE }
  const out: Worn[] = []
  for (const x of list) {
    const { garment, dye, tucked, fastened, thing, as_it_is } = typeof x === "string" ? { garment: x } as Exclude<WearDef, string> : x
    if (!Object.hasOwn(files.garments, garment)) throw unknown("garment", garment, Object.keys(files.garments), more)
    const { why } = files.garments[garment]!
    if (why) throw new Refusal(`the garment ${garment} can't be read: ${why}`, at ? { at } : {})
    if (out.some(o => o.garment === garment)) throw new Refusal(`${garment} is twice in the clothes of one person`, more)
    if (dye !== undefined && !/^#[0-9a-f]{6}$/i.test(dye)) throw new Refusal(`"${dye}" is no color for ${garment}`, { ...more, valid: ["#aa3333"] })
    if (thing !== undefined && at) throw new Refusal(`nobody begins with the thing ${thing} on, since a rule puts that on`, { at, example: `${EXAMPLE}, or self.wear([...self.wears, "${thing}"]) in a rule` })
    if (as_it_is && thing === undefined) throw new Refusal(`${garment} can't be put on as it is, since only a thing of the place lies somewhere`, { ...more, example: `{ garment: "${garment}", thing: "coat", as_it_is: true }` })
    if (fastened !== undefined && thing !== undefined) throw new Refusal(`${thing} is a thing, whose pose says what of it is closed`, { ...more, example: `pose: ({ self }) => ({ fastened: { ${Object.keys(fastened)[0] ?? "NAME"}: self.closed } })` })
    try { fastenedIn({ garment, figure }, files.garments, fastened) } catch (e) { if (!(e instanceof Refusal) || !at) throw e; throw new Refusal(e.why, { ...e.more, at }) }
    out.push({ garment, ...(dye === undefined ? {} : { dye }), ...(tucked === undefined ? {} : { tucked }), ...(fastened === undefined ? {} : { fastened: { ...fastened } }), ...(thing === undefined ? {} : { thing }), ...(as_it_is ? { as_it_is } : {}) })
  }
  if (out.length && !files.bodies.includes(figure)) {
    throw new Refusal(`${figure} can't wear garments, since it has clothes of its own that are a part of its body, or no solid skin for cloth to lie on`, {
      ...(at ? { at } : {}), ...(files.bodies.length ? { valid: files.bodies } : { example: "ichor add character from=FILE game=FOLDER, with a model of someone without clothes" }),
    })
  }
  const loose = tuckedAlone(files, out)
  if (loose) {
    const takers = Object.keys(files.garments).filter(name => files.garments[name]!.takes_in)
    throw new Refusal(`${loose.garment} is tucked in, and nothing that is worn with it takes it in`, { ...(at ? { at } : {}), ...(takers.length ? { valid: takers } : {}), example: `{ garment: "${loose.garment}", tucked: false }, or "takes_in": true in the file of what it goes into` })
  }
  const order = (x: Worn): number => files.garments[x.garment]!.order ?? 0
  return out.sort((a, b) => order(a) - order(b))
}

/** What is tucked in where nothing takes it in. */
const tuckedAlone = <T extends { garment: string; tucked?: boolean }>(files: Files, worn: readonly T[]): T | undefined => worn.find(x => isTucked(files, x) && !worn.some(o => o !== x && files.garments[o.garment]?.takes_in))

/** A garment of an outfit, whether its lower edge is in the trousers, and for a thing the kind of that. */
export interface Part { garment: string; tucked: boolean; kind?: string }
const isSame = (a: Part, b: Part): boolean => a.garment === b.garment && a.tucked === b.tucked && a.kind === b.kind
const isTucked = (files: Files, x: { garment: string; tucked?: boolean }): boolean => x.tucked ?? files.garments[x.garment]?.tucked ?? false

/** The most garments that can go together as someone likes, since each one more doubles the outfits. */
const MOST_ANY = 8
const OUTFITS = 'wardrobe: [["jeans", "tee", "jacket"], { any: ["jeans", "tee"] }]'

/** Reads an outfit for a figure. Its parts are sorted as those of `clothesIn`. */
function outfitIn(files: Files, list: OutfitDef, figure: string, at?: string): Part[] {
  const kinds = new Map<string, string>()
  const worn = clothesIn(files, list.map(x => {
    if (typeof x === "string" || "garment" in x) return x
    const model = files.kinds.get(x.kind)?.model, more = { ...(at ? { at } : {}), example: `wardrobe: [["jeans", { kind: "coat" }]]` }
    if (!isGarment(model)) throw unknown("kind of garment", x.kind, [...files.kinds].filter(([, k]) => isGarment(k.model)).map(([name]) => name), more)
    if (model.figure !== figure) throw new Refusal(`${x.kind} is cut for ${model.figure}, and not for ${figure}`, { ...more, valid: [`{ garment: "${model.garment}", figure: "${figure}" }`] })
    kinds.set(model.garment, x.kind)
    return { garment: model.garment }
  }), figure, at)
  return worn.map(x => ({ garment: x.garment, tucked: isTucked(files, x), ...(kinds.has(x.garment) ? { kind: kinds.get(x.garment)! } : {}) }))
}

/** The outfits that an entry of a wardrobe stands for. Of the choices of `any`, those count that can be worn: a shirt is not tucked in without trousers. */
function outfitsIn(files: Files, x: WardrobeDef[number], figure: string, at?: string): Part[][] {
  if (!("any" in x)) return [outfitIn(files, x, figure, at)]
  if (x.any.length > MOST_ANY) throw new Refusal(`any of ${x.any.length} garments are ${2 ** x.any.length - 1} outfits, and there can be ${MOST_ANY} garments in \`any\``, { ...(at ? { at } : {}), example: OUTFITS })
  return outfitIn(files, x.any, figure, at).reduce<Part[][]>((out, part) => [...out, ...out.map(o => [...o, part])], [[]]).filter(o => !tuckedAlone(files, o))
}

/** What is wrong with the clothes that characters and the player begin with, and with their wardrobes. */
export function wrongClothes(files: Files, library: Library): Refusal[] {
  const out: Refusal[] = []
  const look = (read: () => unknown): void => { try { read() } catch (e) { if (!(e instanceof Refusal)) throw e; out.push(e) } }
  for (const kind of ["player", ...files.characters.keys()]) {
    const { wear = [], wardrobe = [] } = defOf(files, kind), figure = figureOf(files, kind), at = fileOf(kind)
    if (figure === "none" && wear.length + wardrobe.length) {
      out.push(new Refusal("a player who wears something needs a figure", { at, ...(files.bodies.length ? { valid: files.bodies } : {}), example: `player: { figure: "${files.bodies[0] ?? "NAME"}", ${EXAMPLE} }` }))
      continue
    }
    // That a figure is not there is told where it is named.
    if (!library.figures.includes(figure)) continue
    look(() => clothesIn(files, wear, figure, at))
    for (const x of wardrobe) look(() => outfitsIn(files, x, figure, at))
  }
  return out
}

/** What is ready for someone: garments of their own, the kinds of things that they can wear, and the outfits that they can have on. */
export interface Wardrobe { garments: readonly string[]; kinds: readonly string[]; outfits: readonly (readonly Part[])[] }
export const EMPTY: Wardrobe = { garments: [], kinds: [], outfits: [] }
export const canWear = (w: Wardrobe | undefined): boolean => !!w && w.outfits.length > 0

/** The wardrobe of each kind of character, and of "player": what they begin with, and what the game says beside that. What is wrong was refused when the files were loaded, and counts for nothing here. */
export function wardrobes(files: Files): Record<string, Wardrobe> {
  const ready = (who: string): Wardrobe => {
    const outfits: Part[][] = [], figure = figureOf(files, who), { wear = [], wardrobe = [] } = defOf(files, who)
    const add = (read: () => Part[][]): void => {
      try { for (const o of read()) if (o.length && !outfits.some(x => JSON.stringify(x) === JSON.stringify(o))) outfits.push(o) } catch (e) { if (!(e instanceof Refusal)) throw e }
    }
    add(() => [clothesIn(files, wear, figure).map(x => ({ garment: x.garment, tucked: isTucked(files, x) }))])
    for (const x of wardrobe) add(() => outfitsIn(files, x, figure))
    const parts = outfits.flat()
    return { garments: [...new Set(parts.filter(x => x.kind === undefined).map(x => x.garment))], kinds: [...new Set(parts.flatMap(x => x.kind ?? []))], outfits }
  }
  return Object.fromEntries(["player", ...files.characters.keys()].map(who => [who, ready(who)]))
}

/** What someone wears, in the order of the outfit in their wardrobe that it is, or nothing when it is none of these. */
function asStated(files: Files, ready: Wardrobe, worn: Worn[], things: readonly ThingState[]): Worn[] | null {
  if (!worn.length) return worn
  const parts = worn.map(x => partOf(files, x, things)), all = ready.outfits.filter(o => o.length === worn.length && o.every(a => parts.some(b => isSame(a, b))))
  // Two garments of the same order can be stated both ways around.
  const outfit = all.find(o => o.every((a, i) => isSame(a, parts[i]!))) ?? all[0]
  return outfit?.map(a => worn[parts.findIndex(b => isSame(a, b))]!) ?? null
}
function partOf(files: Files, x: Worn, things: readonly ThingState[]): Part {
  const kind = things.find(t => t.name === x.thing)?.kind
  return { garment: x.garment, tucked: isTucked(files, x), ...(kind === undefined ? {} : { kind }) }
}

/** The same as `asStated` for someone in the world, or a refusal with the outfit that their wardrobe is without. */
function needStated(w: World, p: PersonState, worn: Worn[]): Worn[] {
  const { files } = w, stated = asStated(files, w.wardrobes[p.kind] ?? EMPTY, worn, w.s.things)
  if (stated) return stated
  const parts = worn.map(x => partOf(files, x, w.s.things)), names = parts.map(x => x.kind ?? x.garment), last = names.pop()!
  const outfit = `[${parts.map(x => (x.kind !== undefined ? `{ kind: "${x.kind}" }` : x.tucked === isTucked(files, { garment: x.garment }) ? `"${x.garment}"` : `{ garment: "${x.garment}", tucked: ${x.tucked} }`)).join(", ")}]`
  throw new Refusal(`${names.length ? `${names.join(", ")} and ${last} are` : `${last} alone is`} no outfit in the wardrobe of ${p.name}. Add ${outfit} to it in ${fileOf(p.kind)}`, { example: `wardrobe: [${outfit}]` })
}

/** Refuses to take a thing from someone who wears it, when what they have on without it is none of their outfits. */
export function needWithout(w: World, t: ThingState): void {
  const p = t.holder === null ? null : w.person(t.holder)
  if (p?.clothes?.worn.some(x => x.thing === t.name)) needStated(w, p, p.clothes.worn.filter(x => x.thing !== t.name))
}

/** What someone of a kind begins with. A list that is wrong was refused when the files were loaded, and counts for nothing here. */
export function clothesOf(files: Files, kind: string): Clothes {
  try { return { worn: clothesIn(files, defOf(files, kind).wear ?? [], figureOf(files, kind)) } } catch (e) { if (!(e instanceof Refusal)) throw e; return { worn: [] } }
}

/** The clothes of someone who goes on after a change of the files or in a saved game: what a rule put on them, when that is still an outfit of theirs. */
export function keptClothes(files: Files, p: PersonState, ready: Wardrobe | undefined, things: readonly ThingState[]): Clothes {
  if (!p.clothes?.told) return clothesOf(files, p.kind)
  const worn = asStated(files, ready ?? EMPTY, p.clothes.worn.filter(x => x.thing === undefined || things.some(t => t.name === x.thing && t.holder === p.name)), things)
  return worn ? { worn, told: true } : clothesOf(files, p.kind)
}

/** Changes what someone wears. `list` can have things of the place in it, and their names. */
export function putOn(w: World, p: PersonState, list: readonly WearDef[], allowMiss = false): boolean {
  const { files } = w, figure = figureOf(files, p.kind)
  const thingOf = (x: any): ThingState | null => (typeof x === "string" ? (Object.hasOwn(files.garments, x) ? null : w.thing(x)) : x.thing !== undefined ? w.thingOf(x.thing) : "garment" in x ? null : w.thingOf(x))
  const next = needStated(w, p, clothesIn(files, list.map((x: any) => {
    const t = thingOf(x)
    if (!t) return x
    const { model } = w.kindOf(t)
    if (!isGarment(model)) throw new Refusal(`${t.name} is no garment, so nobody can wear it as clothes`, { at: `kinds/${t.kind}.ts`, example: `model: { garment: "${Object.keys(files.garments)[0] ?? "NAME"}", figure: "${figure}" }` })
    if (model.figure !== figure) throw new Refusal(`${t.name} is cut for ${model.figure}, and ${p.name} has the figure ${figure}`, { at: `kinds/${t.kind}.ts`, example: `model: { garment: "${model.garment}", figure: "${figure}" }` })
    if (t.gone) throw new Refusal(`${t.name} was removed, so ${p.name} can't put it on`)
    if (t.holder && t.holder !== p.name) throw new Refusal(`${t.holder} wears ${t.name}, so ${p.name} can't put it on`, { example: `${t.name}.put({ on: "chair" }) takes it off` })
    return { ...(typeof x === "string" || !("garment" in x) ? {} : x), garment: model.garment, thing: t.name }
  }), figure))
  const had = (p.clothes?.worn ?? []).flatMap(x => x.thing ?? []), has = next.flatMap(x => x.thing ?? [])
  for (const x of next) if (x.as_it_is && !had.includes(x.thing!)) {
    const off = piecesOff(w, w.thing(x.thing!)!, p)
    if (off?.length && allowMiss) return false
    if (off?.length) throw new Refusal(`${x.thing} is not on ${p.name} yet: ${off.map(o => `${o.piece} is ${o.cm} cm away`).join(", ")}`, { example: `if (${x.thing}.pieces_off(self)?.length === 0) self.wear([...self.wears, { garment: "${x.garment}", thing: "${x.thing}", as_it_is: true }])` })
  }
  p.clothes = { worn: next, told: true }
  for (const name of has) if (!had.includes(name)) { loosen(w, name); w.dressIn(p, w.thing(name)!) }
  for (const name of had) if (!has.includes(name)) w.comeOff(p, w.thing(name)!)
  return true
}

export interface ClothCue extends Pick<GripDef, "at" | "bone" | "shift" | "strength" | "reach"> {
  time: number
  thing: string
  take_off?: true
  put_on?: true
  if_held?: readonly string[]
  fastened?: Record<string, number | boolean>
  grip?: string
  until?: number
  release?: string
}

/** Keep only data in the task and the action so a save can resume between two cues. */
export function clothTrack(w: World, cues: readonly ClothCue[], seconds: number): ClothCue[] {
  let previous = 0
  return cues.map(c => {
    if (!(c.time >= previous && c.time <= seconds)) throw new Refusal(`cloth cues must run in order from 0 to ${seconds} seconds, got ${c.time} after ${previous}`)
    const t = w.thingOf(c.thing)
    if (!t.cloth) throw new Refusal(`${t.name} is no cloth`)
    if ((c.take_off || c.put_on) && !isGarment(w.kindOf(t).model)) throw new Refusal(`${t.name} is no garment to ${c.take_off ? "take off" : "put on"}`)
    if ([c.grip || c.take_off, c.release, c.put_on, c.fastened].filter(Boolean).length !== 1) throw new Refusal("a cloth cue dresses, undresses, adjusts a fastening, takes hold or lets go")
    if (c.until !== undefined && !(c.until >= c.time && c.until <= seconds)) throw new Refusal(`${c.grip ? "a grip" : c.put_on ? "put_on" : "a cloth cue"} can try until a time from ${c.time} to ${seconds} seconds`)
    if (c.if_held !== undefined && (!Array.isArray(c.if_held) || !c.if_held.length || c.if_held.some(n => typeof n !== "string" || !n))) throw new Refusal("if_held needs one or more grip names")
    if (c.fastened) fastenedIn(clothOf(w, t)!, w.files.garments, c.fastened)
    previous = c.time
    return { ...c, thing: t.name, ...(c.if_held && { if_held: [...c.if_held] }), ...(c.fastened && { fastened: { ...c.fastened } }) }
  })
}

/** Process every cue crossed by a step, including several at the same time. */
export function moveCloth(w: World, p: PersonState, cues: ClothCue[], begun: number): void {
  // Compare on the same clock as the end of the action, including its final cue.
  for (let i = 0; i < cues.length && begun + cues[i]!.time <= w.s.time;) {
    const c = cues[i]!
    const t = w.thingOf(c.thing)
    const until = c.until === undefined ? null : begun + c.until
    if (until !== null && w.s.time > until) { cues.splice(i, 1); continue }
    if (c.if_held && !c.if_held.every(name => w.s.grips.some(g =>
      g.of === t.name && g.name === name && g.holds && g.by && typeof g.by === "object" && "who" in g.by && g.by.who === p.name
    ))) {
      // Grip feedback can arrive a step after the hand reaches the cloth.
      if (until !== null && w.s.time < until) i++
      else cues.splice(i, 1)
      continue
    }
    if (c.put_on) {
      const model = w.kindOf(t).model
      if (!isGarment(model)) throw new Refusal(`${t.name} is no garment to put on`)
      const worn = putOn(w, p, [...(p.clothes?.worn ?? []), { garment: model.garment, thing: t.name, as_it_is: true }], true)
      // Keep trying a moving fit without delaying other hands or garments.
      if (!worn && until !== null && w.s.time < until) { i++; continue }
    }
    cues.splice(i, 1)
    if (c.take_off) {
      if (t.holder !== p.name) throw new Refusal(`${p.name} is not wearing ${t.name}`)
      putOn(w, p, p.clothes!.worn.filter(x => x.thing !== t.name))
    }
    if (c.fastened) adjust(w, t, c.fastened)
    if (c.grip) grip(w, t, c.grip, { ...c, by: p.name }, { begun, until })
    if (c.release) release(w, t.name, c.release)
  }
}

/** The pieces of a garment that is a thing which are not where they belong on someone, with the centimeters that are left. */
export function piecesOff(w: World, t: ThingState, p: PersonState): { piece: string; cm: number }[] | null {
  const model = w.kindOf(t).model
  if (!isGarment(model)) throw new Refusal(`${t.name} is no garment, so nobody can have it on`, { example: 'model: { garment: "jacket", figure: "ben" }' })
  const figure = figureOf(w.files, p.kind)
  if (model.figure !== figure) throw new Refusal(`${t.name} is cut for ${model.figure}, and ${p.name} has the figure ${figure}`, { at: `kinds/${t.kind}.ts`, example: `model: { garment: "${model.garment}", figure: "${figure}" }` })
  return host.piecesOff(t.slot, p === w.s.player ? 1 : p.slot + 2)
}

const WARDROBE = `export default character({
  figure: "NAME",
  wear: ["jeans", { garment: "tee", dye: "#aa3333" }],
  wardrobe: [["jeans", "tee", "jacket"]],
  events: {
    go_out({ self }) { self.wear([...self.wears, "jacket"]) },
    come_in({ self }) { self.wear(self.wears.filter(w => w.garment !== "jacket")) },
  },
})`

/** What `ichor help clothes` says. */
const listed = (what: string, names: string[]): string => (names.length ? `, ${what} ${names.join(", ")}` : "")
export function clothesHelp(library: Library): object {
  const all = Object.entries(library.garments).sort(([, a], [, b]) => (a.order ?? 0) - (b.order ?? 0))
  return {
    ok: true, about: "`wear` of a character, and of the player in game.ts, is what they have on: garments of real cloth that hang, fold and swing by themselves. self.wear([...]) and player.wear([...]) change all of it at once, at any time, to another outfit of their `wardrobe`.",
    garments: all.length ? Object.fromEntries(all.map(([name, g]) => [name, g.why ? `can't be read: ${g.why}` : `${g.title}, ${g.fabric}, order ${g.order}${g.tucked ? ", tucked in" : ""}${g.takes_in ? ", others can be tucked into it" : ""}${listed("held at", g.grips ?? [])}${listed("fastened with", Object.entries(g.fastenings ?? {}).map(([n, f]) => `${n} (${f.kind}${f.closed ? "" : ", open"})`))}`])) : "there are none yet: they are files assets/clothes/NAME/NAME.garment.json",
    fit: library.bodies.length ? `These figures can wear them: ${library.bodies.join(", ")}. The clothes of all others are a part of their body` : "No figure here can wear them: the clothes of the figures of the library are a part of their body. ichor add character makes one out of a model of someone without clothes",
    example: WARDROBE,
    over_and_under: "The order of a garment says what it goes over: a jacket with 40 is outside of a shirt with 20, however the list has them. { garment: \"shirt\", tucked: true } has the lower edge of a shirt in the trousers or the skirt that is worn with it: the outermost garment below it whose file has \"takes_in\": true.",
    wardrobe: `All outfits that someone comes to have on beside that of wear, from the skin outwards. Working out how one lies takes seconds, so ichor pack does that for each of them, and a rule that puts on another one is refused. Colors make no other outfit, and nothing at all needs no entry. { any: ["jeans", "tee", "jacket"] } are all 7 choices of these, for a game in which the player picks clothes, with ${MOST_ANY} garments at most.`,
    things: 'A garment can be a thing, which is the same cloth: model: { garment: "jacket", figure: "NAME" } in kinds/coat.ts. It lies on a chair, is gripped like any cloth, and self.wear([...self.wears, world.thing("coat")]) puts it on, with ["jeans", "tee", { kind: "coat" }] in the wardrobe. When it comes off, it lies around them as it did, until coat.put({ on: "chair" }) or grips move it. ichor help GarmentModel',
    open_and_closed: 'self.wear([{ garment: "jacket", fastened: { chest: false } }]) puts it on with that button open, and changes it at once when they wear it already. For a thing its pose says so: fastened: { chest: self.buttoned }. What a file has under `fastenings` can be opened and closed. ichor help Fastened',
    getting_into_it: 'A clip can do the whole act: grips hold the coat at places that its file names, coat.grip("right", { at: "front_left", by: self, bone: "right_hand" }), and the clip moves the arms into the sleeves. ichor help Grip',
    make: "ichor help patterns tells how to write the file of a garment",
    others: "For rigid accessories such as glasses use ichor help worn. A cloth hat can be a garment.",
  }
}
