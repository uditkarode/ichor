/** The level of a place, as main.ts and the world use it. The parts behind it are pure functions of what they are given. */
import { ANYBODY, builtAs } from "./figures.js"
import { scenes } from "../bases/all.js"
import type { Scene } from "./areas.js"
import { areaOf, base, baseNames, isIn, names, standingIn } from "./areas.js"
import { removable } from "./scenery.js"
import type { Facing, PlaceFacts, WhereFacts } from "./areas.js"
import type { Files } from "./defs.js"
import { isCloth, sizeOfCloth } from "./cloth.js"
import { told } from "./facts.js"
import { fill, settle } from "./fill.js"
import { onLand } from "./swimming.js"
import type { Filled, KindFacts, Placed } from "./fill.js"
import type { Base } from "./handover.js"
import { host } from "./host.js"
import type { V3 } from "./host.js"
import type { Level } from "./map.js"
import { plan } from "./plan.js"
import type { Plan, PlanDef } from "./plan.js"
import { questions } from "./questions.js"
import type { Questions } from "./questions.js"
import { Refusal } from "./refusal.js"
import { outward, turned } from "./flat.js"
import { solidsOf } from "./solids.js"
import type { Solid } from "./solids.js"
import { entry } from "./trace.js"

export type { Placed, Plan, PlanDef, Questions }
export interface Laid {
  name: string
  base: Base
  map: Level
  start: { at: V3; heading: number }
  /** Works out where all things are. `sizes` are those of the library's models. What is wrong with the place goes to `problems`. */
  fill(sizes: Record<string, V3>, problems: Refusal[]): Map<string, Placed>
  /** Tells how the engine counts the things, by the names of all in their order. */
  count(names: readonly string[]): void
  /** Tells where the people are while the place runs, "player" among them, and which things take no room: those that are hidden or in a hand. */
  follow(someone: (name: string) => V3 | null, away: (name: string) => boolean): void
  /** A labelled picture and the facts of the place as it was filled. */
  plan(how: Omit<PlanDef, "name">): Plan
  /** The names of all areas. */
  areas: readonly string[]
  questions: Questions
}

const PERSON: KindFacts = { person: true, model: "", body: "still", use: false }

const known = new WeakMap<object, readonly Solid[]>()
/** The solid parts of a model, worked out once for as long as its file stays as it is. */
function partsFor(def: { readonly size: V3; readonly parts?: object[] }): readonly Solid[] {
  const had = known.get(def)
  if (had) return had
  const made = solidsOf(def.parts ?? [], def.size)
  known.set(def, made)
  return made
}

/** Whether the pose of a thing says that it does not show at first. A pose that needs more than its own state counts as shown. */
function hides(files: Files, name: string, kind: string, state: object): boolean {
  const k = files.kinds.get(kind)
  if (!k?.pose) return false
  try { return k.pose({ self: { ...k.state, ...state, name, kind }, world: { state: { ...files.game.state }, time: 0, stage: "play" } }).shown === false } catch { return false }
}

/** The scenes that a place can be built on: those of the engine and those of the game. */
export const scenesOf = (files: Files): Readonly<Record<string, Scene>> => ({ ...scenes, ...Object.fromEntries(files.bases) })

/** What a level has to know about the kinds of a game. */
export function kindFacts(files: Files, sizes: Record<string, V3>): Record<string, KindFacts> {
  const out: Record<string, KindFacts> = {}
  for (const [name, k] of files.kinds) {
    const model = typeof k.model === "string" ? k.model : `${isCloth(k.model) ? "cloth" : "box"} of ${name}`, own = files.models.get(model)
    const size = typeof k.model === "string" ? own?.size ?? sizes[model] : isCloth(k.model) ? sizeOfCloth(k.model, files.garments) : k.model.box
    out[name] = { person: false, ...(own?.parts ? { parts: () => partsFor(own) } : {}), model, body: k.body === "flying" ? "thin" : k.body ?? "still", use: !!k.carry || k.on?.["use"] !== undefined, ...(isCloth(k.model) ? { drapes: true } : {}), ...(size ? { size } : {}), ...(own?.top === undefined ? {} : { top: own.top }), ...(files.origins.has(model) ? { from: files.origins.get(model)! } : {}), ...(own?.hinge && own.hinge !== "middle" ? { hinge: own.hinge } : {}), weight: told(files, k, k.model, "weight"), stands: told(files, k, k.model, "stands"), inside: told(files, k, k.model, "inside"), joins: told(files, k, k.model, "joins") }
  }
  for (const [name, c] of files.characters) { const { height, eyes } = builtAs(files, c.figure); out[name] = { person: true, model: c.figure, body: "still", use: false, size: [0.5, height, 0.5], eyes } }
  return out
}

export function levelOf(files: Files, name: string): Laid {
  const def = files.places.get(name)!, place = def as unknown as PlaceFacts, layout = base(place, scenesOf(files), [...files.materials.keys()], { begin: land => host.land(land), at: (x, z) => host.landAt(x, z) })
  let sizes: Record<string, V3> = {}, kinds: Record<string, KindFacts> = {}
  let filled: Filled = { things: {}, start: { at: layout.start.at, heading: 0 }, spots: layout.spots, refused: [] }
  let numbers = new Map<string, number>()
  /** The same without what rules changed. */
  let placed = filled, counted = numbers
  let someone: (name: string) => V3 | null = () => null
  let away: (name: string) => boolean = () => false
  const number = (n: string): number => numbers.get(n) ?? -1
  /** The things as they are now, for those that a question is about. */
  const now = (): Record<string, Placed> => {
    const out: Record<string, Placed> = {}
    for (const n in filled.things) Object.defineProperty(out, n, { enumerable: true, configurable: true, get: () => current(filled.things[n]!) })
    return out
  }
  const current = (p: Placed): Placed => {
    const goes = p.person ? someone(p.name) : null
    if (goes) return { ...p, at: goes, block: { ...p.block, at: [goes[0], goes[1] + p.block.half[1], goes[2]] }, area: areaOf(layout, [goes[0], goes[1] + 0.1, goes[2]]), on: null }
    const i = number(p.name)
    if (i < 0) return p
    const { at, turn } = host.where(i), moved = Math.hypot(at[0] - p.at[0], at[1] - p.at[1], at[2] - p.at[2]) > 0.02
    const heading = Math.atan2(-2 * (turn[0] * turn[2] + turn[3] * turn[1]), 1 - 2 * (turn[0] * turn[0] + turn[1] * turn[1]))
    if (!moved && Math.abs(Math.sin((heading - p.heading) / 2)) < 0.02) return p
    const c = Math.cos(heading - p.heading), s = Math.sin(heading - p.heading), dx = p.block.at[0] - p.at[0], dz = p.block.at[2] - p.at[2]
    const middle: V3 = [at[0] + dx * c - dz * s, at[1] + p.block.at[1] - p.at[1], at[2] + dx * s + dz * c]
    return { ...p, at, heading, turn: turned(heading), block: { ...p.block, at: middle, turn: heading }, area: areaOf(layout, [at[0], at[1] + 0.1, at[2]]), on: moved ? null : p.on, ...(moved && p.faces ? { faces: false } : {}), top: p.top + at[1] - p.at[1], walled: p.walled && !moved, front: null, swing: null }
  }
  const spots = (): Record<string, V3> => { const player = someone("player"); return player ? { ...filled.spots, player } : filled.spots }
  const ask = questions(layout, { things: now, spots, kinds: () => kinds, number, eyes: () => builtAs(files, files.game.player?.figure).eyes }, onLand())
  return {
    name, base: layout.base, start: filled.start, questions: ask,
    map: {
      at: spot => filled.spots[spot] ?? null,
      spots: () => Object.keys(filled.spots),
      areaOf: at => areaOf(layout, at),
      isIn: (at, area) => isIn(layout, at, area),
      resolve(who, kind, where) {
        // The player has no kind of their own.
        const things = now(), asked = Object.values(where)
        for (const n in things) if (n !== who && !asked.includes(n) && away(n)) delete things[n]
        const got = settle({ ...layout, spots: filled.spots }, things, { player: PERSON, ...kinds }, onLand(), who, { put: kind, where: where as WhereFacts & { facing?: Facing } }, number)
        if (!(got instanceof Refusal)) return got
        const { at: _, ...more } = got.more
        throw new Refusal(got.why, more)
      },
      anywhere(area, random) {
        const a = layout.areas[area]
        if (!a) return null
        const [x, z] = outward(a.axes, (random() * 2 - 1) * (a.hu - 0.3), (random() * 2 - 1) * (a.hv - 0.3))
        const y = host.open(x, z) ?? a.floor
        return isIn(layout, [x, y + 0.1, z], area) ? [x, y, z] : null
      },
      enter(who, kind, at, heading, n) {
        const k = kinds[kind], size = k?.person ? k.size ?? [0.5, ANYBODY.height, 0.5] : this.sizeOf(k?.model ?? kind)
        const placed: Placed = { name: who, kind, person: k?.person ?? false, body: k?.body ?? "still", at, heading, turn: turned(heading), block: { at: [at[0], at[1] + size[1] / 2, at[2]], half: [size[0] / 2, size[1] / 2, size[2] / 2], turn: heading }, area: areaOf(layout, [at[0], at[1] + 0.1, at[2]]), on: null, top: at[1] + (k?.top ?? size[1]), walled: false, front: null, swing: null }
        filled = { ...filled, things: { ...filled.things, [who]: placed } }
        if (n >= 0) numbers.set(who, n)
      },
      leave(who) {
        const { [who]: _, ...things } = filled.things
        filled = { ...filled, things }
        numbers.delete(who)
      },
      anew() { filled = placed; numbers = new Map(counted) },
      before: (what, from) => ask.before(what, from),
      sizeOf: model => files.models.get(model)?.size ?? sizes[model] ?? kinds[model.replace(/^(box|cloth) of /, "")]?.size ?? (() => { throw new Refusal(`nobody knows how large ${model} is`, { at: `assets/${model}` }) })(),
    },
    fill(library, problems) {
      sizes = library
      kinds = kindFacts(files, library)
      const stated = new Set(Object.entries(place.things).filter(([, p]) => (p.where as { hidden?: boolean }).hidden).map(([n]) => n))
      for (const [n, p] of Object.entries(place.things)) if (!stated.has(n) && hides(files, n, p.put, (p.where as { state?: object }).state ?? {})) problems.push(new Refusal(`${n} does not show at first, and its place does not say so: with \`hidden\`, so that nothing is thought to stand there`, { at: entry(`places/${name}.js`, `things.${n}`), example: "hidden: true" }))
      filled = placed = fill(place, layout, kinds, onLand(), stated)
      this.start = filled.start
      problems.push(...[...layout.refused, ...filled.refused].map(r => new Refusal(r.why, { ...r.more, at: r.more.at?.startsWith("kinds/") ? r.more.at : entry(`places/${name}.js`, r.more.at ?? "") })))
      return new Map(Object.entries(filled.things))
    },
    count(names) { counted = new Map(names.map((n, i) => [n, i])); numbers = new Map(counted) },
    follow(find, isAway) { someone = find; away = isAway },
    plan: how => plan(place, layout, filled, { name, ...how }),
    areas: Object.keys(layout.areas),
  }
}

/** The spots of a place that someone can come to. */
export function spotsOf(files: Files, place: string): string[] {
  const { areas } = names(files.places.get(place)! as unknown as PlaceFacts, scenesOf(files))
  return Object.entries(areas).flatMap(([area, spots]) => [area, ...spots.map(s => `${area}.${s}`)])
}
/** The names that out/names.d.ts needs: areas of all places and their scenes with their spots, surfaces and scenes. */
export function knownPlaces(files: Files): { areas: Record<string, string[]>; surfaces: string[]; scenery: string[]; bases: string[] } {
  const areas: Record<string, string[]> = {}, surfaces = new Set<string>(), scenery = new Set<string>(), all = scenesOf(files)
  for (const p of files.places.values()) {
    const n = names(p as unknown as PlaceFacts, all)
    for (const a in n.areas) areas[a] = [...new Set([...areas[a] ?? [], ...n.areas[a]!])]
    for (const s of n.surfaces) surfaces.add(s)
    if (p.base !== undefined) for (const s of removable(standingIn(p.base, all))) scenery.add(s)
  }
  return { areas, surfaces: [...surfaces], scenery: [...scenery], bases: [...baseNames(all)] }
}
