/** Turns what the compiler prints into answers with the names that would have been right. */
import { clipsOf } from "./animals.js"
import type { Files } from "./defs.js"
import { entries } from "./help.js"
import { knownPlaces } from "./level.js"
import type { Library } from "./library.js"
import { nearest } from "./refusal.js"
import { mostOf, unspawned } from "./spawn.js"
import { stancesOf } from "./stances.js"
import type { Told } from "./trace.js"

/** The numbers of what the compiler says about names that nothing uses. */
export const UNUSED = ["6133", "6192", "6196", "6198", "6199", "6205"]

/** Those of imports that lead to nothing. */
export const IMPORTS = ["1192", "2305", "2307", "2613", "2614", "2724"]
/** Those of parts of an object or a call that are missing or unknown. */
export const SHAPES = ["2353", "2554", "2555", "2561", "2739", "2740", "2741"]

/** The words of each type that is only words, such as LookName. */
function wordsOf(types: string): Record<string, () => string[]> {
  return Object.fromEntries([...types.replace(/\/\*[^]*?\*\//g, "").matchAll(/^ {2}export type (\w+) =((?:\s*\|?\s*"[^"\n]*")+)/gm)].map(([, name, list]) => [name!, () => [...list!.matchAll(/"([^"]*)"/g)].map(w => w[1]!)]))
}

/** All that a value of a type has, with what it takes over from other types. */
function membersOf(type: string, types: string): string[] {
  const all = entries(types), out = new Set([...type.matchAll(/(\w+)\??:/g)].map(m => m[1]!)), seen = new Set<string>()
  const add = (text: string): void => {
    for (const [name] of text.matchAll(/\b[A-Z]\w+/g)) {
      const e = all.find(x => x.name === name)
      if (!e || seen.has(name)) continue
      seen.add(name)
      for (const m of e.members) out.add(m.name)
      if (e.members.length) add(e.code.split("\n")[0]!)
    }
  }
  add(type.replace(/\{.*\}/, ""))
  return [...out]
}

/** Kinds whose state has a name that every thing or character has already. */
function takenNames(files: Files, types: string): Told[] {
  const of = (all: ReadonlyMap<string, { state?: object }>, type: string): Told[] => {
    const own = new Set(membersOf(type, types))
    return [...all].flatMap(([name, k]) => Object.keys(k.state ?? {}).filter(key => own.has(key)).map(key => ({
      why: `the state of ${name} can't have the name "${key}", since ${type === "Thing" ? "every thing" : "every character"} has that already`, at: `kinds/${name}.ts`, valid: [`my_${key}`, `${key}_of_${name}`],
    })))
  }
  return [...of(files.kinds, "Thing"), ...of(files.characters, "Person")]
}

/** How the name of something that rules spawn gets among those that a game knows. */
const named = (name: string): string => `names: ["${name}"] in the file of its kind, when rules spawn it with that name`

/**
 * What `text` tells, which is empty or has the `lines` of the compiler and the `types` of the engine. Each mistake is one line,
 * and the lines below it that begin with a space belong to it. `counts` tells which numbers of the compiler to tell about.
 * Without `game` its names are not known yet, and mistakes about them can't be told from others.
 */
export function explain(text: string, game: { files: Files; library: Library } | null, counts: (number: string) => boolean): Told[] {
  if (!text) return []
  const { lines: printed, types } = JSON.parse(text) as { lines: string; types: string }
  const lists: Record<string, () => string[]> = wordsOf(types)
  if (game) {
    const { files, library } = game
    Object.assign(lists, {
      KindName: () => [...new Set([...files.kinds.keys(), ...files.characters.keys(), ...files.models.keys(), ...Object.keys(library.models)])],
      Spawns: () => [...files.kinds.keys(), ...files.characters.keys()].filter(k => !files.plain.has(k) && mostOf(files, k) !== undefined),
      ThingName: () => [...files.places.values()].flatMap(p => Object.keys(p.things)),
      AreaName: () => Object.keys(knownPlaces(files).areas),
      Spot: () => Object.entries(knownPlaces(files).areas).flatMap(([a, spots]) => [a, ...spots.map(s => `${a}.${s}`)]),
      SurfaceName: () => knownPlaces(files).surfaces,
      SceneryName: () => knownPlaces(files).scenery,
      ModelName: () => [...files.models.keys(), ...Object.keys(library.models)],
      MaterialName: () => [...files.materials.keys(), ...lists["EngineMaterial"]!()],
      FigureName: () => library.figures,
      GarmentName: () => Object.keys(library.garments),
      ClipName: () => [...files.clips.keys()],
      Stance: () => stancesOf(files),
      Act: () => [...lists["Gesture"]!(), ...files.clips.keys(), ...lists["AnimalAct"]!(), ...clipsOf(library.animals)],
      PlaceName: () => [...files.places.keys()],
      BaseName: () => knownPlaces(files).bases,
      SoundName: () => [...files.sounds.keys()],
      RecordingName: () => [...files.recordings.keys()],
    })
  }
  const out: Told[] = game ? takenNames(game.files, types) : [], clash = new Set(out.map(t => t.at))
  let skipped = false
  const lines = printed.split("\n").map(l => l.replace(/ with 'exactOptionalPropertyTypes: true'\. Consider adding 'undefined' to the types? of the target('s properties)?/, "")).filter(l => l.trim())
  for (const [i, line] of lines.entries()) {
    const m = /^(.*?)\((\d+),(\d+)\): error TS(\d+): (.*)$/.exec(line)
    if (!m) {
      // The lines below a mistake lead from the whole type down to the part that is wrong, which the last one tells.
      if (skipped) continue
      const last = out[out.length - 1]
      if (!last) out.push({ why: line.trim() })
      else if (!lines[i + 1]?.startsWith(" ") && !last.valid) last.why = `${last.why.length > 160 ? "" : `${last.why} `}${line.trim()}`
      continue
    }
    const number = m[4]!
    const file = m[1]!.replace(/^.*?((?:kinds|places|ui|cutscenes|dialogues|texts|assets|tests|shared|kernels)\/[^/]+|game\.ts|[^/]+)$/, "$1")
    const why = m[5]!.replace(/State<NoInfer<(.*?)>>/g, "$1").replace(/import\("ichor"\)\./g, "").replace(/\(\(index: number\) => string \| undefined\) \| /g, "")
    const t: Told = { why, at: `${file}:${m[2]}` }
    // The types of a thing whose state has a name twice fit nothing, so what else is told about its file follows from that.
    if (!counts(number) || clash.has(file)) { skipped = true; continue }
    skipped = false
    // Code for `ichor run` may return something in some cases only.
    if (number === "7030" && file === "run.ts") continue
    // What follows from a mistake that is already told.
    if (/on type 'never'/.test(why) && out[out.length - 1]?.at === t.at) continue
    const word = /^(?:Type|Argument of type) '"([^"]*)"' is not assignable to (?:type|parameter of type) '(.*?)'/.exec(why)
    if (word) {
      const names = Object.keys(lists).filter(n => new RegExp(`\\b${n}\\b`).test(word[2]!))
      const valid = names.length ? names.flatMap(n => lists[n]!()) : [...word[2]!.matchAll(/"([^"]*)"/g)].map(x => x[1]!)
      // Where a single kind can be spawned, the compiler has the name of that one in place of the type.
      const spawns = game ? lists["Spawns"]!() : [], spawned = names.includes("Spawns") || (!names.length && spawns.length === 1 && valid.length === 1 && valid[0] === spawns[0])
      if (spawned && lists["KindName"]!().includes(word[1]!)) {
        const { why: none, more } = unspawned(game!.files, word[1]!)
        t.why = none
        t.example = more.at ? `${more.example} in ${more.at}` : more.example!
        skipped = true
      }
      else if (valid.length) { t.valid = nearest(word[1]!, [...new Set(valid)]); t.why = `"${word[1]}" is not a name that fits here${names.length ? ` (${names.join(" or ")})` : ""}` }
      if (names.includes("ThingName")) t.example = named(word[1]!)
      if (names.includes("FigureName")) t.why += `, and the game has no folder assets/figures/${word[1]}`
    }
    const other = /types 'ThingName' and '"([^"]*)"' have no overlap/.exec(why)
    if (other) { t.why = `nothing is named "${other[1]}"`; t.valid = nearest(other[1]!, lists["ThingName"]!()); t.example = named(other[1]!) }
    const absent = /'(\w+)' does not exist (?:on|in) type '(.*)'/.exec(why)
    if (absent && !/Did you mean/.test(why)) {
      const valid = membersOf(absent[2]!, types)
      // A name that the type has deeper inside is one of the state.
      if (valid.includes(absent[1]!) && /\bstate\?:/.test(absent[2]!)) [t.why, t.example] = [`${absent[1]!} is a part of its state`, `state: { ${absent[1]!}: ... }`]
      else if (valid.length) t.valid = nearest(absent[1]!, valid.filter(v => v !== absent[1]))
    }
    if (absent?.[2] === "Put") [t.why, t.example] = ["each of the things is what put(...) returns: its kind, and where it goes", `lamp: put("lamp", { ${absent[1] === "in" ? "in: \"hall\", against: \"north\"" : "on: \"desk\""} })`]
    if (/(?:parameter of )?type 'never'\.?$/.test(why) && /^Argument|^Type/.test(why)) {
      t.example = "a list that begins empty says what it is for: names: [] as string[]"
      // Where no kind can be spawned, the compiler says the same of a kind that is.
      if (game && word && lists["KindName"]!().includes(word[1]!) && !lists["Spawns"]!().length) t.example = `to spawn it, most: 8 in kinds/${word[1]}.ts. Otherwise ${t.example}`
    }
    const missing = /"ichor"' has no exported member (?:named )?'(\w+)'/.exec(why)
    if (missing) t.valid = nearest(missing[1]!, [...types.matchAll(/^ {2}export (?:function|const|interface|type) (\w+)/gm)].map(x => x[1]!))
    out.push(t)
  }
  return out
}
