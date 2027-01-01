/** Writes the names of a game as types, so that the compiler can refuse a wrong one. */
import type { Files } from "./defs.js"

export interface Known {
  /** Areas of all places with their spots, surfaces to put things on, and scenes to build on. */
  areas: Record<string, string[]>
  surfaces: string[]
  /** What stands in the scenes and can be taken away. */
  scenery: string[]
  bases: string[]
  /** Kinds that rules can spawn. */
  spawned: string[]
  /** What the library has. */
  models: string[]
  figures: string[]
  garments: string[]
  /** The places that the files of all garments name for grips. */
  grips: string[]
  /** The movements that the game brings itself. */
  clips: string[]
  /** Clips of the figures that are animals. */
  animalClips: string[]
}

const quoted = (names: Iterable<string>): string => [...names].map(n => JSON.stringify(n)).join(" | ") || "never"
const all = (names: Iterable<string>): string => [...names].map(n => `${JSON.stringify(n)}: true`).join("; ")

export function declared(files: Files, known: Known): string {
  const kinds = [...files.kinds.keys(), ...files.characters.keys()].filter(k => !files.plain.has(k)).sort()
  const main = [...files.texts].find(([, t]) => t.main)?.[0]
  const things = new Map<string, Set<string>>()
  for (const p of files.places.values()) for (const [name, put] of Object.entries(p.things)) things.set(name, (things.get(name) ?? new Set()).add(put.put))
  // What is spawned without a name is called after its kind, with a number.
  const numbered = known.spawned.filter(k => [...things].every(([n, of]) => !new RegExp(`^${k}_\\d+$`).test(n) || [...of].every(x => x === k)))
  for (const [kind, { names }] of [...files.kinds, ...files.characters]) for (const n of names ?? []) things.set(n, (things.get(n) ?? new Set()).add(kind))
  return `// The engine writes this file from the files of the game. Changes to it are lost.
${kinds.map((k, i) => `import type kind_${i} from "../kinds/${k}.js"`).join("\n")}
import type the_game from "../game.js"
${main === undefined ? "" : `import type the_texts from "../texts/${main}.js"\n`}declare module "ichor" {
  interface Shared { game: typeof the_game }
  interface Languages { ${all(files.texts.keys())} }
${main === undefined ? "" : "  interface TextFile { texts: typeof the_texts }\n"}  interface Kinds { ${[...kinds.map((k, i) => `${JSON.stringify(k)}: typeof kind_${i}`), ...[...files.plain].map(k => `${JSON.stringify(k)}: Kind<{}>`)].join("; ")} }
  interface Things { ${[...things].map(([n, k]) => `${JSON.stringify(n)}: ${quoted(k)}`).concat(numbered.map(k => `[spawned: \`${k}_\${number}\`]: ${JSON.stringify(k)}`)).join("; ")} }
  interface Spawns { ${all(known.spawned)} }
  interface Areas { ${Object.entries(known.areas).map(([a, spots]) => `${JSON.stringify(a)}: ${quoted(spots)}`).join("; ")} }
  interface Surfaces { ${all(known.surfaces)} }
  interface Scenery { ${all(known.scenery)} }
  interface Models { ${all(new Set([...files.models.keys(), ...known.models]))} }
  interface Materials { ${all(files.materials.keys())} }
  interface AnimalClips { ${all(known.animalClips)} }
  interface Figures { ${all(known.figures)} }
  interface Garments { ${all(known.garments)} }
  interface GarmentGrips { ${all(known.grips)} }
  interface Clips { ${all(known.clips)} }
  interface Places { ${all(files.places.keys())} }
  interface ModalScreens { ${all([...files.screens].filter(([, def]) => def.modal).map(([name]) => name))} }
  interface Cutscenes { ${all(files.cutscenes.keys())} }
  interface Dialogues { ${all(files.dialogues.keys())} }
  interface Bases { ${all(known.bases)} }
  interface Sounds { ${all(files.sounds.keys())} }
  interface Recordings { ${all(files.recordings.keys())} }
}
`
}
