/**
 * Clothes: which garments people wear, and which have to be ready for them.
 *
 * The rules only say who wears what. The engine makes the cloth of a garment when a place is loaded, for each one who can come to
 * wear it there, so the file of their kind says which garments these are.
 */
import type { Files, WearDef } from "./defs.js"
import { Refusal, unknown } from "./refusal.js"
import type { Library } from "./library.js"
import type { PersonState } from "./world.js"

/** What a garment file says about itself, or why it can't be read. Those with a higher `order` go over those with a lower one. */
export interface GarmentFacts { title?: string; order?: number; fabric?: string; tucked?: boolean; why?: string }

/** A garment that someone wears. Without a dye it has that of its file, and without `tucked` it hangs as its file says. */
export interface Worn { garment: string; dye?: string; tucked?: boolean }
/** All that someone wears, from the skin outwards, and whether a rule said so. Until then it is what their file says. */
export interface Clothes { worn: Worn[]; told?: boolean }

/** The figure of a kind of character, or of the player, whose kind is "player". */
const figureOf = (files: Files, kind: string): string => (kind === "player" ? files.game.player?.figure : files.characters.get(kind)?.figure) ?? "none"
const wearOf = (files: Files, kind: string): readonly WearDef[] => (kind === "player" ? files.game.player?.wear : files.characters.get(kind)?.wear) ?? []
/** The garments that rules can put on them besides those that they begin with. */
const wardrobeOf = (files: Files, kind: string): readonly string[] => {
  const begins = wearOf(files, kind).map(x => (typeof x === "string" ? x : x.garment))
  return ((kind === "player" ? files.game.player?.wardrobe : files.characters.get(kind)?.wardrobe) ?? []).filter(g => !begins.includes(g))
}

const EXAMPLE = 'wear: ["jeans", { garment: "tee", dye: "#aa3333" }]'

/** Reads a list of clothes, sorted from those on the skin to those over all others. `figure` is the body that they go on. */
export function clothesIn(files: Files, list: readonly WearDef[], figure: string, at?: string): Worn[] {
  const more = { ...(at ? { at } : {}), example: EXAMPLE }
  const out: Worn[] = []
  for (const x of list) {
    const { garment, dye, tucked } = typeof x === "string" ? { garment: x, dye: undefined, tucked: undefined } : x
    if (!Object.hasOwn(files.garments, garment)) throw unknown("garment", garment, Object.keys(files.garments), more)
    const { why } = files.garments[garment]!
    if (why) throw new Refusal(`the garment ${garment} can't be read: ${why}`, at ? { at } : {})
    if (out.some(o => o.garment === garment)) throw new Refusal(`${garment} is twice in the clothes of one person`, more)
    if (dye !== undefined && !/^#[0-9a-f]{6}$/i.test(dye)) throw new Refusal(`"${dye}" is no color for ${garment}`, { ...more, valid: ["#aa3333"] })
    out.push({ garment, ...(dye === undefined ? {} : { dye }), ...(tucked === undefined ? {} : { tucked }) })
  }
  if (out.length && !files.bodies.includes(figure)) {
    throw new Refusal(`${figure} can't wear garments, since it has clothes of its own that are a part of its body, or no solid skin for cloth to lie on`, {
      ...(at ? { at } : {}), ...(files.bodies.length ? { valid: files.bodies } : { example: "ichor add character from=FILE game=FOLDER, with a model of someone without clothes" }),
    })
  }
  const order = (x: Worn): number => files.garments[x.garment]!.order ?? 0
  return out.sort((a, b) => order(a) - order(b))
}

/** What is wrong with the clothes that characters and the player begin with, and with those that rules can put on them. */
export function wrongClothes(files: Files): Refusal[] {
  const out: Refusal[] = []
  const look = (list: readonly WearDef[], figure: string, at: string): void => {
    try { clothesIn(files, list, figure, at) } catch (e) { if (!(e instanceof Refusal)) throw e; out.push(e) }
  }
  const all = (kind: string): WearDef[] => [...wearOf(files, kind), ...wardrobeOf(files, kind)]
  for (const [name, c] of files.characters) look(all(name), c.figure, `kinds/${name}.ts`)
  const { figure } = files.game.player ?? {}, wear = all("player")
  if (wear.length && (figure === undefined || figure === "none")) out.push(new Refusal("a player who wears something needs a figure", { at: "game.ts", ...(files.bodies.length ? { valid: files.bodies } : {}), example: `player: { figure: "${files.bodies[0] ?? "NAME"}", ${EXAMPLE} }` }))
  else if (wear.length) look(wear, figure!, "game.ts")
  return out
}

/** The garments that each kind of character, and "player", can come to wear: those that they begin with, and those that rules can put on them. */
export function wardrobes(files: Files): Record<string, readonly string[]> {
  const ready = (who: string): string[] => {
    if (!files.bodies.includes(figureOf(files, who))) return []
    const all = [...wearOf(files, who).map(x => (typeof x === "string" ? x : x.garment)), ...wardrobeOf(files, who)]
    return [...new Set(all)].filter(name => Object.hasOwn(files.garments, name))
  }
  return Object.fromEntries(["player", ...files.characters.keys()].map(who => [who, ready(who)]))
}

/** What someone of a kind begins with. A list that is wrong was refused when the files were loaded, and counts for nothing here. */
export function clothesOf(files: Files, kind: string): Clothes {
  try { return { worn: clothesIn(files, wearOf(files, kind), figureOf(files, kind)) } } catch (e) { if (!(e instanceof Refusal)) throw e; return { worn: [] } }
}

/** The clothes of someone who goes on after a change of the files or in a saved game: what a rule put on them, as far as it is still ready for them. */
export const keptClothes = (files: Files, p: PersonState, ready: readonly string[]): Clothes =>
  (p.clothes?.told ? { worn: p.clothes.worn.filter(x => ready.includes(x.garment)), told: true } : clothesOf(files, p.kind))

/** Changes what someone wears. `ready` are the garments that were made for them. */
export function dress(files: Files, p: PersonState, list: readonly WearDef[], ready: readonly string[]): void {
  const next = clothesIn(files, list, figureOf(files, p.kind))
  const missing = next.map(x => x.garment).filter(g => !ready.includes(g))
  if (missing.length) {
    throw new Refusal(`rules can't put ${missing.join(" and ")} on ${p.name}, since no file says that they do, and cloth is made ready when a place is loaded`, {
      at: p.kind === "player" ? "game.ts" : `kinds/${p.kind}.ts`, valid: ready, example: `wardrobe: ${JSON.stringify([...wardrobeOf(files, p.kind), ...missing])}`,
    })
  }
  p.clothes = { worn: next, told: true }
}

const WARDROBE = `export default character({
  figure: "NAME",
  wear: ["jeans", { garment: "tee", dye: "#aa3333" }],
  wardrobe: ["jacket"],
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
    names: "Garments are made ready when a place is loaded, for each one who can come to wear them. So `wardrobe` of a character, and of the player in game.ts, has those that rules put on them later, as the jacket here.",
    make: "ichor help patterns tells how to write the file of a garment",
    things: "Hats, glasses, bags and the like are things: ichor help worn",
  }
}
