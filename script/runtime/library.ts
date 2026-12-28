/** The models that are there without a game: those out of parts in script/library, and those from files in assets/props. */
import type { Files, Made, ModelDef } from "./defs.js"
import { host } from "./host.js"
import type { V3 } from "./host.js"
import type { Recording } from "./recordings.js"
import type { AnimalBody } from "./animals.js"

export interface Library {
  /** The sizes of all of them, by name. */
  models: Record<string, V3>
  /** Those out of parts. */
  parts: Map<string, ModelDef>
  figures: string[]
  /** The sound files of the game. */
  sounds: Recording[]
  /** Those of the figures that are animals. */
  animals: Record<string, AnimalBody>
}

/** Reads what is there. A model out of parts goes before one from a file with the same name, because the files may be missing. */
export function readLibrary(): Library {
  const { models, figures, animals, sounds } = JSON.parse(host.library() || "{}") as { models?: Record<string, V3>; figures?: string[]; animals?: Record<string, AnimalBody>; sounds?: Recording[] }
  const made = (globalThis as unknown as { files_of_library?: Record<string, Made> }).files_of_library ?? {}
  const parts = new Map(Object.entries(made).flatMap(([name, m]) => (m.of === "model" ? [[name, m.def] as const] : [])))
  return { models: { ...models, ...Object.fromEntries([...parts].map(([name, def]) => [name, def.size])) }, parts, figures: figures ?? [], animals: animals ?? {}, sounds: sounds ?? [] }
}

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
