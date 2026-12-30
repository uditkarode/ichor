/** The models that are there without a script of the game: those out of parts in script/library, those from files in assets/props, and model files in the game's assets/. */
import type { Files, Made, ModelDef } from "./defs.js"
import { host } from "./host.js"
import { Refusal } from "./refusal.js"
import type { V3 } from "./host.js"
import type { Recording } from "./recordings.js"
import type { AnimalBody } from "./animals.js"
import type { PersonBody } from "./figures.js"
import type { GarmentFacts } from "./clothes.js"

/** A model file in assets/, as the engine measured it, why it can't be read or an empty text, its clips, and what somebody has to state before it can be shown. */
export interface ModelFile { file: string; size: V3; why: string; clips: string[]; missing: string[] }

export interface Library {
  /** The sizes of all of them, by name. */
  models: Record<string, V3>
  /** Those out of parts. */
  parts: Map<string, ModelDef>
  figures: string[]
  /** The sound files and the model files of the game. */
  sounds: Recording[]
  files: ModelFile[]
  /** Those of the figures that are animals. */
  animals: Record<string, AnimalBody>
  /** Those that are people, and what is wrong with the files of others. */
  people: Record<string, PersonBody>
  broken: Record<string, string>
  /** What each figure looks like. */
  about: Record<string, string>
  /** Those of the figures that garments fit, and the garments of the engine and of the game. */
  bodies: string[]
  garments: Record<string, GarmentFacts>
}

/** Reads what is there. A model out of parts goes before one from a file with the same name, because the files may be missing. */
export function readLibrary(): Library {
  const { models, figures, animals, people, broken, about, bodies, garments, sounds, files } = JSON.parse(host.library() || "{}") as { models?: Record<string, V3>; figures?: string[]; animals?: Record<string, AnimalBody>; people?: Library["people"]; broken?: Library["broken"]; about?: Library["about"]; bodies?: string[]; garments?: Record<string, GarmentFacts>; sounds?: Recording[]; files?: ModelFile[] }
  const made = (globalThis as unknown as { files_of_library?: Record<string, Made> }).files_of_library ?? {}
  const parts = new Map(Object.entries(made).flatMap(([name, m]) => (m.of === "model" ? [[name, m.def] as const] : [])))
  return { models: { ...models, ...Object.fromEntries([...parts].map(([name, def]) => [name, def.size])) }, parts, figures: figures ?? [], animals: animals ?? {}, people: people ?? {}, broken: broken ?? {}, about: about ?? {}, bodies: bodies ?? [], garments: garments ?? {}, sounds: sounds ?? [], files: files ?? [] }
}

/** The name of a model file: that of the file without its folder and its ending, with _ for all that no name can have. */
export const nameOf = (file: string): string => file.slice(file.lastIndexOf("/") + 1).replace(/\.\w+$/, "").replace(/\W+/g, "_").replace(/^(?=\d)/, "_")

const rounded = (size: V3): string => JSON.stringify(size.map(x => Number(x.toPrecision(3))))

/** The size of a file that is turned by some degrees. */
const turnedSize = ([wide, high, deep]: V3, turn: number): V3 => (Math.abs(turn) % 180 === 90 ? [deep, high, wide] : [wide, high, deep])

/**
 * Makes the model files of a game known by their names, and gives models without a `size` that of their file. A model that a script
 * describes goes before a file with the same name. The front of a file looks to +z, and that of a model to -z.
 */
export function takeModels(files: Files, library: Library): Refusal[] {
  const out: Refusal[] = []
  const known = new Map(library.files.map(f => [f.file, f]))
  for (const [name, def] of files.models) {
    const at = `assets/${name}`, f = def.file === undefined ? null : known.get(def.file.replace(/^\.\//, ""))
    if (f?.why) out.push(new Refusal(`the file ${f.file} can't be read: ${f.why}`, { at }))
    if (f) files.clips_there.set(name, f.clips)
    if (def.size) continue
    if (def.file === undefined) out.push(new Refusal("a model out of parts needs a size", { at, example: "size: [1, 1, 1]" }))
    else if (!f) out.push(new Refusal(`there is no file assets/${def.file}`, { at, ...(known.size ? { valid: [...known.keys()] } : {}) }))
    else if (def.hidden?.length) out.push(new Refusal("a file with hidden nodes needs a size, because that of its file has them in it", { at, example: `size: ${rounded(f.size)}` }))
    else if ((def.turn ?? 0) % 90) out.push(new Refusal("a file with a turn other than 90, 180 and 270 needs a size", { at, example: `size: ${rounded(f.size)}` }))
    files.models.set(name, { ...def, size: f && !f.why ? turnedSize(f.size, def.turn ?? 0) : [1, 1, 1] })
  }
  // Packages often have the same model as both kinds of file, and a .glb is whole by itself.
  const isWhole = (f: ModelFile): number => (f.file.toLowerCase().endsWith(".glb") ? 0 : 1)
  for (const f of [...library.files].sort((a, b) => isWhole(a) - isWhole(b))) {
    const name = nameOf(f.file)
    if (f.why || files.models.has(name) || files.materials.has(name) || files.bases.has(name)) continue
    files.models.set(name, { size: f.size, file: f.file, turn: 180 })
    files.clips_there.set(name, f.clips)
    if (f.missing.length && used(files).has(name)) out.push(new Refusal(f.missing.join(". "), { at: `assets/${f.file}`, example: `ichor add model assets/${f.file} game=GAME` }))
  }
  const named = used(files)
  for (const f of library.files) if (f.why && named.has(nameOf(f.file)) && !files.models.has(nameOf(f.file)) && !files.kinds.has(nameOf(f.file))) out.push(new Refusal(`it can't be read: ${f.why}`, { at: `assets/${f.file}` }))
  return out
}

/** The names of the models that places and kinds ask for. */
const used = (files: Files): Set<unknown> => new Set([...[...files.places.values()].flatMap(p => Object.values(p.things).map(t => t.put)), ...[...files.kinds.values()].map(k => k.model)])

/** What is lower than this many meters is in nobody's way. */
const WALKED_OVER = 0.05

/** Makes a kind of each model that a place puts by its name, for things that only stand there. */
export function plainKinds(files: Files, library: Library): void {
  for (const p of files.places.values()) for (const { put } of Object.values(p.things)) {
    if (files.kinds.has(put) || files.characters.has(put) || !(files.models.has(put) || put in library.models)) continue
    // A rug and the like is walked over.
    const flat = (files.models.get(put)?.size ?? library.models[put]!)[1] < WALKED_OVER
    files.kinds.set(put, { model: put, ...(flat ? { body: "thin" } : {}) })
    files.plain.add(put)
  }
}

/** Adds the models out of parts that kinds of the game name to those of the game, for their model and for poses with another one. */
export function takeUsed(files: Files, library: Library, paths: readonly string[]): void {
  const text = paths.filter(p => p.startsWith("kinds/")).map(p => host.file(`${p}.js`)).join("\n")
  const named = new Set([...text.matchAll(/["'`](\w+)["'`]/g)].map(m => m[1]!))
  for (const k of files.kinds.values()) if (typeof k.model === "string") named.add(k.model)
  for (const [name, def] of library.parts) if (named.has(name) && !files.models.has(name)) files.models.set(name, def)
}
