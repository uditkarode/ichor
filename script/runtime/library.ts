/** The models that are there without a script of the game: those out of parts in script/library, those from files in assets/props, and model files in the game's assets/. */
import type { Files, Made, ModelDef } from "./defs.js"
import { host } from "./host.js"
import { Refusal } from "./refusal.js"
import type { V3 } from "./host.js"
import type { Recording } from "./recordings.js"
import type { AnimalBody } from "./animals.js"
import type { PersonBody } from "./figures.js"
import type { GarmentFacts } from "./clothes.js"

/** A model file in assets/, as the engine measured it, with where the middle of its bottom is in it, why it can't be read or an empty text, its clips, and what somebody has to state before it can be shown. */
export interface ModelFile { file: string; size: V3; from: V3; why: string; clips: string[]; missing: string[] }

export interface Library {
  /** The sizes of all of them, by name. */
  models: Record<string, V3>
  /** Those that script/library describes: those out of parts, and what is said there of those from files in assets/props. */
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
  const parts = new Map(Object.entries(made).flatMap(([name, m]) => {
    if (m.of !== "model") return []
    const size = m.def.parts ? m.def.size : models?.[name]
    return size ? [[name, { ...m.def, size }] as const] : []
  }))
  return { models: { ...models, ...Object.fromEntries([...parts].map(([name, def]) => [name, def.size])) }, parts, figures: figures ?? [], animals: animals ?? {}, people: people ?? {}, broken: broken ?? {}, about: about ?? {}, bodies: bodies ?? [], garments: garments ?? {}, sounds: sounds ?? [], files: files ?? [] }
}

/** The name of a model file: that of the file without its folder and its ending, with _ for all that no name can have. */
export const nameOf = (file: string): string => file.slice(file.lastIndexOf("/") + 1).replace(/\.\w+$/, "").replace(/\W+/g, "_").replace(/^(?=\d)/, "_")

const rounded = (size: V3): string => JSON.stringify(size.map(x => Number(x.toPrecision(3))))

/** The size of a file that is turned by some degrees. */
export const turnedSize = ([wide, high, deep]: V3, turn: number): V3 => (Math.abs(turn) % 180 === 90 ? [deep, high, wide] : [wide, high, deep])

/** Where the middle of the bottom of a model is from the origin of its file, or what is missing to tell that. */
function fromOrigin(def: ModelDef, f: ModelFile | null | undefined, at: string): V3 | Refusal {
  if (def.file === undefined) return new Refusal('a model out of parts has no file with an origin, and its own is [0, 0, 0] of its parts', { at, example: 'origin: "middle"' })
  if (!f || f.why) return [0, 0, 0]
  const turn = def.turn ?? 0
  if (turn % 90) return new Refusal('with origin: "file" a file can be turned by 90, 180 and 270 degrees', { at, valid: ["0", "90", "180", "270"], example: "turn: 180" })
  if (def.hidden?.length) return new Refusal('with origin: "file" no nodes of a file can be hidden, because what is left of it can begin elsewhere', { at, example: 'origin: "middle"' })
  const c = Math.cos(turn * Math.PI / 180), s = Math.sin(turn * Math.PI / 180), [x, y, z] = f.from, own = turnedSize(f.size, turn), size = def.size ?? own
  return [(x * c - z * s) * size[0] / own[0], y * size[1] / own[1], (x * s + z * c) * size[2] / own[2]]
}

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
    if (def.origin === "file") {
      const from = fromOrigin(def, f, at)
      if (from instanceof Refusal) out.push(from)
      else files.origins.set(name, from)
    }
    const check = (parts: readonly object[]) => {
      for (const p of parts as { geometry?: { dynamic?: boolean }; parts?: object[] }[]) {
        if (p.geometry?.dynamic && (parts !== def.parts || parts.length !== 1))
          out.push(new Refusal("a dynamic mesh must be the only part of its model", { at }))
        if (p.parts) check(p.parts)
      }
    }
    if (def.parts) check(def.parts)
    if (def.size) continue
    if (def.file === undefined) out.push(new Refusal("a model out of parts needs a size", { at, example: "size: [1, 1, 1]" }))
    else if (!f) out.push(new Refusal(`there is no file assets/${def.file}`, { at, ...(known.size ? { valid: [...known.keys()] } : {}) }))
    else if (def.hidden?.length) out.push(new Refusal("a file with hidden nodes needs a size, because that of its file has them in it", { at, example: `size: ${rounded(f.size)}` }))
    else if ((def.turn ?? 0) % 90) out.push(new Refusal("a file with a turn other than 90, 180 and 270 needs a size", { at, example: `size: ${rounded(f.size)}` }))
    files.models.set(name, { ...def, size: f && !f.why ? turnedSize(f.size, def.turn ?? 0) : [1, 1, 1] })
  }
  // Packages often have the same model as both kinds of file, and a .glb is whole by itself.
  const isWhole = (f: ModelFile): number => (f.file.toLowerCase().endsWith(".glb") ? 0 : 1)
  const named = used(files), taken = new Map<string, string>(), stem = (file: string): string => file.replace(/\.\w+$/, "")
  for (const f of [...library.files].sort((a, b) => isWhole(a) - isWhole(b))) {
    const name = nameOf(f.file), other = taken.get(name)
    if (f.why || files.materials.has(name) || files.bases.has(name)) continue
    if (other !== undefined && stem(other) !== stem(f.file) && named.has(name)) out.push(new Refusal(`two files have the name ${name}: assets/${other} and assets/${f.file}. A script says which one it is`, { at: `assets/${f.file}`, example: `// assets/${name}.ts\nimport { model } from "ichor"\nexport default model({ file: "${other}" })` }))
    if (files.models.has(name)) continue
    taken.set(name, f.file)
    files.models.set(name, { size: f.size, file: f.file, turn: 180 })
    files.clips_there.set(name, f.clips)
    if (f.missing.length && named.has(name)) out.push(new Refusal(f.missing.join(". "), { at: `assets/${f.file}`, example: `ichor add model assets/${f.file} game=GAME` }))
  }
  for (const f of library.files) if (f.why && named.has(nameOf(f.file)) && !files.models.has(nameOf(f.file)) && !files.kinds.has(nameOf(f.file))) out.push(new Refusal(`it can't be read: ${f.why}`, { at: `assets/${f.file}` }))
  return out
}

/** The names of the models that places and kinds ask for. */
const used = (files: Files): Set<unknown> => new Set([...[...files.places.values()].flatMap(p => Object.values(p.things).map(t => t.put)), ...[...files.kinds.values()].map(k => k.model)])

/** Makes a kind of each model that a place puts by its name, for things that only stand there. */
export function plainKinds(files: Files, library: Library): void {
  for (const p of files.places.values()) for (const { put } of Object.values(p.things)) {
    if (files.kinds.has(put) || files.characters.has(put) || !(files.models.has(put) || put in library.models)) continue
    files.kinds.set(put, { model: put })
    files.plain.add(put)
  }
}

/** Adds the models out of parts that kinds of the game use to those of the game. */
export function takeUsed(files: Files, library: Library): void {
  const named = new Set([...files.kinds.values()].flatMap(k => [k.model, ...k.forms ?? [], ...k.shows ?? []]))
  for (const [name, def] of library.parts) if (named.has(name) && !files.models.has(name)) files.models.set(name, def)
}
