/**
 * Clothes: which garments people wear, and which have to be ready for them.
 *
 * The rules only say who wears what. The engine makes the cloth of a garment when a place is loaded, for each one who can come to
 * wear it there, so a garment has to be named in the files of the game before someone puts it on.
 */
import type { Files, WearDef } from "./defs.js"
import { host } from "./host.js"
import { Refusal, unknown } from "./refusal.js"
import type { Library } from "./library.js"
import { inBrackets, quoted } from "./spawn.js"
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

/**
 * The garments that each kind of character, and "player", can come to wear: those that they begin with, and those in quotes where a
 * file calls `wear`. In the file of a kind `self.wear` is about that kind, `player.wear` is about the player, and any other call can
 * be about everybody. A call without a garment in quotes can be about each one that is in quotes somewhere.
 */
export function wardrobes(files: Files, paths: readonly string[]): Record<string, readonly string[]> {
  const isGarment = (name: string): boolean => Object.hasOwn(files.garments, name)
  const texts = paths.map(path => [path, host.file(`${path}.js`)] as const)
  let all: string[] | null = null
  const anywhere = (): string[] => (all ??= [...new Set(texts.flatMap(([, text]) => quoted(text)).filter(isGarment))])
  const calls: { who: string | null; names: string[] }[] = []
  for (const [path, text] of texts) {
    const kind = /^kinds\/(\w+)$/.exec(path)?.[1]
    for (const m of text.matchAll(/(\w*)\.wear\(/g)) {
      const names = quoted(inBrackets(text, m.index + m[0].length - 1)).filter(isGarment)
      calls.push({ who: m[1] === "player" ? "player" : m[1] === "self" && kind ? kind : null, names: names.length ? names : anywhere() })
    }
  }
  const ready = (who: string): string[] => {
    if (!files.bodies.includes(figureOf(files, who))) return []
    const begins = wearOf(files, who).map(x => (typeof x === "string" ? x : x.garment)).filter(isGarment)
    return [...new Set([...begins, ...calls.filter(c => c.who === null || c.who === who).flatMap(c => c.names)])]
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
  const missing = next.find(x => !ready.includes(x.garment))
  if (missing) throw new Refusal(`${missing.garment} was not made for ${p.name}, since no call of wear has its name in quotes`, { valid: ready, example: `self.wear(["${missing.garment}"])` })
  p.clothes = { worn: next, told: true }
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
    make: "ichor help patterns tells how to write the file of a garment",
    things: "Hats, glasses, bags and the like are things: ichor help worn",
  }
}
