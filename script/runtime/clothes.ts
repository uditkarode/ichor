/**
 * Clothes: which garments people wear, and which have to be ready for them.
 *
 * The rules only say who wears what. The engine makes the cloth of a garment when a place is loaded, for each one who can come to
 * wear it there, so a garment has to be named in the files of the game before someone puts it on. A garment can be a thing of the
 * place, too, and then it is that same cloth that someone wears.
 */
import { isGarment, loosen } from "./cloth.js"
import type { Files, WearDef } from "./defs.js"
import { host } from "./host.js"
import { Refusal, unknown } from "./refusal.js"
import type { Library } from "./library.js"
import { inBrackets, quoted } from "./spawn.js"
import type { PersonState, ThingState, World } from "./world.js"

/** What a garment file says about itself, or why it can't be read. Those with a higher `order` go over those with a lower one. `size` is how large its largest piece is, in meters across and up. */
export interface GarmentFacts { title?: string; order?: number; fabric?: string; tucked?: boolean; size?: [number, number]; pieces?: string[]; why?: string }

/** A garment that someone wears. Without a dye it has that of its file, and without `tucked` it hangs as its file says. `thing` is the thing that it is, and
 * `as_it_is` tells that it goes on as it lay when it was put on. */
export interface Worn { garment: string; dye?: string; tucked?: boolean; thing?: string; as_it_is?: boolean }
/** All that someone wears, from the skin outwards, and whether a rule said so. Until then it is what their file says. */
export interface Clothes { worn: Worn[]; told?: boolean }

/** The figure of a kind of character, or of the player, whose kind is "player". */
const figureOf = (files: Files, kind: string): string => (kind === "player" ? files.game.player?.figure : files.characters.get(kind)?.figure) ?? "none"
const wearOf = (files: Files, kind: string): readonly WearDef[] => (kind === "player" ? files.game.player?.wear : files.characters.get(kind)?.wear) ?? []

const EXAMPLE = 'wear: ["jeans", { garment: "tee", dye: "#aa3333" }]'

/** Reads a list of clothes, sorted from those on the skin to those over all others. `figure` is the body that they go on. */
export function clothesIn(files: Files, list: readonly WearDef[], figure: string, at?: string): Worn[] {
  const more = { ...(at ? { at } : {}), example: EXAMPLE }
  const out: Worn[] = []
  for (const x of list) {
    const { garment, dye, tucked, thing, as_it_is } = typeof x === "string" ? { garment: x } as Exclude<WearDef, string> : x
    if (!Object.hasOwn(files.garments, garment)) throw unknown("garment", garment, Object.keys(files.garments), more)
    const { why } = files.garments[garment]!
    if (why) throw new Refusal(`the garment ${garment} can't be read: ${why}`, at ? { at } : {})
    if (out.some(o => o.garment === garment)) throw new Refusal(`${garment} is twice in the clothes of one person`, more)
    if (dye !== undefined && !/^#[0-9a-f]{6}$/i.test(dye)) throw new Refusal(`"${dye}" is no color for ${garment}`, { ...more, valid: ["#aa3333"] })
    if (thing !== undefined && at) throw new Refusal(`nobody begins with the thing ${thing} on, since a rule puts that on`, { at, example: `${EXAMPLE}, or self.wear([...self.wears, "${thing}"]) in a rule` })
    if (as_it_is && thing === undefined) throw new Refusal(`${garment} can't be put on as it is, since only a thing of the place lies somewhere`, { ...more, example: `{ garment: "${garment}", thing: "coat", as_it_is: true }` })
    out.push({ garment, ...(dye === undefined ? {} : { dye }), ...(tucked === undefined ? {} : { tucked }), ...(thing === undefined ? {} : { thing }), ...(as_it_is ? { as_it_is } : {}) })
  }
  if (out.length && !files.bodies.includes(figure)) {
    throw new Refusal(`${figure} can't wear garments, since it has clothes of its own that are a part of its body, or no solid skin for cloth to lie on`, {
      ...(at ? { at } : {}), ...(files.bodies.length ? { valid: files.bodies } : { example: "ichor add character from=FILE game=FOLDER, with a model of someone without clothes" }),
    })
  }
  const order = (x: Worn): number => files.garments[x.garment]!.order ?? 0
  return out.sort((a, b) => order(a) - order(b))
}

/** What is wrong with the clothes that characters and the player begin with. */
export function wrongClothes(files: Files): Refusal[] {
  const out: Refusal[] = []
  const look = (list: readonly WearDef[], figure: string, at: string): void => {
    try { clothesIn(files, list, figure, at) } catch (e) { if (!(e instanceof Refusal)) throw e; out.push(e) }
  }
  for (const [name, c] of files.characters) if (c.wear) look(c.wear, c.figure, `kinds/${name}.ts`)
  const { wear, figure } = files.game.player ?? {}
  if (wear?.length && (figure === undefined || figure === "none")) out.push(new Refusal("a player who wears something needs a figure", { at: "game.ts", ...(files.bodies.length ? { valid: files.bodies } : {}), example: `player: { figure: "${files.bodies[0] ?? "NAME"}", ${EXAMPLE} }` }))
  else if (wear) look(wear, figure!, "game.ts")
  return out
}

/** What was made ready for someone: garments of their own, and the kinds of things that they can wear. */
export interface Wardrobe { garments: readonly string[]; kinds: readonly string[] }
export const EMPTY: Wardrobe = { garments: [], kinds: [] }
export const canWear = (w: Wardrobe | undefined): boolean => !!w && w.garments.length + w.kinds.length > 0

/**
 * The garments that each kind of character, and "player", can come to wear: those that they begin with, and those in quotes where a
 * file calls `wear`. In the file of a kind `self.wear` is about that kind, `player.wear` is about the player, and any other call can
 * be about everybody. A call without a garment in quotes can be about each one that is in quotes somewhere. Things that are garments can
 * be put on by all with the figure that they are cut for whom some call can be about.
 */
export function wardrobes(files: Files, paths: readonly string[]): Record<string, Wardrobe> {
  const isKnown = (name: string): boolean => Object.hasOwn(files.garments, name)
  const texts = paths.map(path => [path, host.file(`${path}.js`)] as const)
  let all: string[] | null = null
  const anywhere = (): string[] => (all ??= [...new Set(texts.flatMap(([, text]) => quoted(text)).filter(isKnown))])
  const calls: { who: string | null; names: string[] }[] = []
  for (const [path, text] of texts) {
    const kind = /^kinds\/(\w+)$/.exec(path)?.[1]
    for (const m of text.matchAll(/(\w*)\.wear\(/g)) {
      const names = quoted(inBrackets(text, m.index + m[0].length - 1)).filter(isKnown)
      calls.push({ who: m[1] === "player" ? "player" : m[1] === "self" && kind ? kind : null, names: names.length ? names : anywhere() })
    }
  }
  const things = [...files.kinds].flatMap(([name, { model }]) => (isGarment(model) ? [[name, model.figure] as const] : []))
  const ready = (who: string): Wardrobe => {
    const figure = figureOf(files, who), about = calls.filter(c => c.who === null || c.who === who)
    if (!files.bodies.includes(figure)) return EMPTY
    const begins = wearOf(files, who).map(x => (typeof x === "string" ? x : x.garment)).filter(isKnown)
    return { garments: [...new Set([...begins, ...about.flatMap(c => c.names)])], kinds: about.length ? things.filter(([, f]) => f === figure).map(([name]) => name) : [] }
  }
  return Object.fromEntries(["player", ...files.characters.keys()].map(who => [who, ready(who)]))
}

/** What someone of a kind begins with. A list that is wrong was refused when the files were loaded, and counts for nothing here. */
export function clothesOf(files: Files, kind: string): Clothes {
  try { return { worn: clothesIn(files, wearOf(files, kind), figureOf(files, kind)) } } catch (e) { if (!(e instanceof Refusal)) throw e; return { worn: [] } }
}

/** The clothes of someone who goes on after a change of the files or in a saved game: what a rule put on them, as far as it is still ready for them. */
export function keptClothes(files: Files, p: PersonState, ready: Wardrobe | undefined, things: readonly ThingState[]): Clothes {
  if (!p.clothes?.told) return clothesOf(files, p.kind)
  const stays = (x: Worn): boolean => (x.thing === undefined ? !!ready?.garments.includes(x.garment) : things.some(t => t.name === x.thing && t.holder === p.name && !!ready?.kinds.includes(t.kind)))
  return { worn: p.clothes.worn.filter(stays), told: true }
}

/** Changes what someone wears. `list` can have things of the place in it, and their names. */
export function putOn(w: World, p: PersonState, list: readonly WearDef[]): void {
  const { files } = w, figure = figureOf(files, p.kind), ready = w.wardrobes[p.kind] ?? EMPTY
  const thingOf = (x: any): ThingState | null => (typeof x === "string" ? (Object.hasOwn(files.garments, x) ? null : w.thing(x)) : x.thing !== undefined ? w.thingOf(x.thing) : "garment" in x ? null : w.thingOf(x))
  const next = clothesIn(files, list.map((x: any) => {
    const t = thingOf(x)
    if (!t) return x
    const { model } = w.kindOf(t)
    if (!isGarment(model)) throw new Refusal(`${t.name} is no garment, so nobody can wear it as clothes`, { at: `kinds/${t.kind}.ts`, example: `model: { garment: "${Object.keys(files.garments)[0] ?? "NAME"}", figure: "${figure}" }` })
    if (model.figure !== figure) throw new Refusal(`${t.name} is cut for ${model.figure}, and ${p.name} has the figure ${figure}`, { at: `kinds/${t.kind}.ts`, example: `model: { garment: "${model.garment}", figure: "${figure}" }` })
    if (t.gone) throw new Refusal(`${t.name} was removed, so ${p.name} can't put it on`)
    if (t.holder && t.holder !== p.name) throw new Refusal(`${t.holder} wears ${t.name}, so ${p.name} can't put it on`, { example: `${t.name}.put({ on: "chair" }) takes it off` })
    return { ...(typeof x === "string" || !("garment" in x) ? {} : x), garment: model.garment, thing: t.name }
  }), figure)
  const missing = next.find(x => x.thing === undefined && !ready.garments.includes(x.garment))
  if (missing) throw new Refusal(`${missing.garment} was not made for ${p.name}, since no call of wear has its name in quotes`, { valid: ready.garments, example: `self.wear(["${missing.garment}"])` })
  const had = (p.clothes?.worn ?? []).flatMap(x => x.thing ?? []), has = next.flatMap(x => x.thing ?? [])
  p.clothes = { worn: next, told: true }
  for (const name of has) if (!had.includes(name)) { loosen(w, name); w.dressIn(p, w.thing(name)!) }
  for (const name of had) if (!has.includes(name)) w.comeOff(p, w.thing(name)!)
}

const WARDROBE = `export default character({
  figure: "NAME",
  wear: ["jeans", { garment: "tee", dye: "#aa3333" }],
  state: { cold: false },
  events: {
    go_out({ self }) { self.wear([...self.wears, "jacket"]) },
    come_in({ self }) { self.wear(self.wears.filter(w => w.garment !== "jacket")) },
  },
})`

/** What `ichor help clothes` says. */
export function clothesHelp(library: Library): object {
  const all = Object.entries(library.garments).sort(([, a], [, b]) => (a.order ?? 0) - (b.order ?? 0))
  return {
    ok: true, about: "`wear` of a character, and of the player in game.ts, is what they have on: garments of real cloth that hang, fold and swing by themselves. self.wear([...]) and player.wear([...]) change all of it at once, at any time.",
    garments: all.length ? Object.fromEntries(all.map(([name, g]) => [name, g.why ? `can't be read: ${g.why}` : `${g.title}, ${g.fabric}, order ${g.order}${g.tucked ? ", in the trousers" : ""}`])) : "there are none yet: they are files assets/clothes/NAME/NAME.garment.json",
    fit: library.bodies.length ? `These figures can wear them: ${library.bodies.join(", ")}. The clothes of all others are a part of their body` : "No figure here can wear them: the clothes of the figures of the library are a part of their body. ichor add character makes one out of a model of someone without clothes",
    example: WARDROBE,
    over_and_under: "The order of a garment says what it goes over: a jacket with 40 is outside of a shirt with 20, however the list has them. { garment: \"shirt\", tucked: true } has the lower edge of a shirt in the trousers.",
    names: "Garments are made ready when a place is loaded, for each one who can come to wear them. So their names have to be in quotes in `wear` or in a call of wear, as they are here.",
    things: 'A garment can be a thing, which is the same cloth: model: { garment: "jacket", figure: "NAME" } in kinds/coat.ts. It lies on a chair, is gripped like any cloth, and self.wear([...self.wears, world.thing("coat")]) puts it on. When it comes off, it lies around them as it did, until coat.put({ on: "chair" }) or grips move it. ichor help GarmentModel',
    make: "ichor help patterns tells how to write the file of a garment",
    others: "Hats, glasses, bags and the like are things that are no cloth: ichor help worn",
  }
}
