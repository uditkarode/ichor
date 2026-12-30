/**
 * Things and characters that rules bring into a place while it runs.
 *
 * The bodies and the pictures of all things are made when a place is loaded. For each kind that a file spawns, some spare ones
 * are made too, which nobody meets or draws until `spawn` gives them out. `remove` hands them back. The numbers of the spare
 * ones come after those of what the place itself has.
 */
import { freshCloth, loosen } from "./cloth.js"
import type { Data, Files, KindDef, Put } from "./defs.js"
import { clothesOf } from "./clothes.js"
import { host } from "./host.js"
import type { Q4, V3 } from "./host.js"
import { cloned } from "./kernels.js"
import { resting } from "./people.js"
import { badName, Refusal, unknown } from "./refusal.js"
import { add, byHeading, flat, headingOf, headingTo, RADIANS, times, turned, unit } from "./vec.js"
import { freshPose } from "./world.js"
import type { PersonState, ThingState, World } from "./world.js"

/** The numbers that the engine has for the spare ones of each kind, and the model that things of it begin with. */
export interface Spares { things: Record<string, readonly number[]>; people: Record<string, readonly number[]>; models: Record<string, string> }
export const NO_SPARES: Spares = { things: {}, people: {}, models: {} }

/** How many spawned ones of a kind there can be when it does not say. A character has a figure of its own, which takes memory. */
const MOST = { thing: 64, person: 8 } as const
export const mostOf = (files: Files, kind: string): number => {
  const k = files.kinds.get(kind)
  return Math.max(Math.round(k ? k.most ?? MOST.thing : files.characters.get(kind)?.most ?? MOST.person), 0)
}

/** What a rule says about something new: where as in `put`, and the rest of it. */
export type SpawnDef = Record<string, unknown> & { at?: string | V3; in?: string; facing?: string | number; state?: Record<string, Data>; name?: string; speed?: V3; seconds?: number; up?: V3; turn?: Q4; patrol?: string[]; wait?: number; items?: string[] }

// --- What the files of a game spawn

/** The part of a text from an open bracket up to the one that closes it. */
export function inBrackets(text: string, from: number): string {
  let deep = 0
  for (let i = from; i < text.length; i++) {
    const c = text[i]!
    if (c === '"' || c === "'" || c === "`") { for (i++; i < text.length && text[i] !== c; i++) if (text[i] === "\\") i++; continue }
    if (c === "(" || c === "{" || c === "[") deep++
    if ((c === ")" || c === "}" || c === "]") && --deep === 0) return text.slice(from + 1, i)
  }
  return text.slice(from + 1)
}
export const quoted = (text: string): string[] => [...text.matchAll(/["'](\w+)["']/g)].map(m => m[1]!)

/** The kinds in quotes that a file hands to its own functions, but for those that it only puts, asks for or compares. */
const handed = (text: string): string[] => [...text.matchAll(/(\w*)([([,:?]\s*)["'](\w+)["']/g)].filter(m => !(m[2]!.startsWith("(") && ["put", "all", "has", "thing"].includes(m[1]!))).map(m => m[3]!)

/**
 * The kinds that a file spawns, each with the names that it gives to them. A call whose first value has no kind in quotes, as in a
 * function that several files use, can be about any kind in `others`.
 */
export function spawnedIn(text: string, isKind: (name: string) => boolean, others: () => readonly string[]): Map<string, Set<string>> {
  const out = new Map<string, Set<string>>()
  for (const m of text.matchAll(/\.(?:spawn|launch)\(/g)) {
    const call = inBrackets(text, m.index + m[0].length - 1)
    const first = quoted(call.split(/,(?=\s*[{[(\w])/)[0]!).filter(isKind)
    const name = /\bname:\s*["'](\w+)["']/.exec(call)?.[1]
    for (const kind of first.length ? first : others()) {
      const names = out.get(kind) ?? new Set<string>()
      if (name) names.add(name)
      out.set(kind, names)
    }
    for (const item of quoted(/\bitems:\s*\[([^\]]*)\]/.exec(call)?.[1] ?? "").filter(isKind)) if (!out.has(item)) out.set(item, new Set())
  }
  return out
}
/** The same for all files that `place` can run rules of, or for the whole game without one. */
export function spawnedBy(files: Files, paths: readonly string[], place?: string): Map<string, Set<string>> {
  const out = new Map<string, Set<string>>()
  const isKind = (n: string): boolean => files.kinds.has(n) || files.characters.has(n)
  const texts = paths.filter(path => {
    const [folder, name] = path.split("/") as [string, string | undefined]
    return place === undefined || !name || !((folder === "places" && name !== place) || (folder === "tests" && files.tests.get(name)?.place !== place))
  }).map(path => host.file(`${path}.js`))
  let all: string[] | null = null
  const others = (): string[] => (all ??= [...new Set(texts.flatMap(handed).filter(isKind))])
  for (const text of texts) {
    for (const [kind, names] of spawnedIn(text, isKind, others)) out.set(kind, new Set([...out.get(kind) ?? [], ...names]))
  }
  // What characters have with them from the first moment on.
  for (const [name, def] of files.places) if (place === undefined || name === place) for (const p of Object.values(def.things)) for (const item of itemsOf(p)) if (!out.has(item)) out.set(item, new Set())
  // Something that is aimed gives light when it shoots.
  if ([...files.kinds.values()].some(k => k.aim)) out.set(FLASH, new Set())
  return out
}

/** The kinds of the things that a character of a place comes with. The files are read here before anything is checked, so `put` can be missing. */
export const itemsOf = (p: Partial<Put>): readonly string[] => (p.where?.["items"] as readonly string[] | undefined) ?? []

/** The light at the muzzle of what shoots, which is a model of the library. */
export const FLASH = "muzzle_flash"

// --- Giving them out

/** The number of a spare one that is free. It goes around, so that one that was just handed back rests for a while. */
function free(w: World, kind: string, list: readonly number[], used: (slot: number) => boolean): number {
  const next = w.s.turns[kind] ?? 0
  for (let i = 0; i < list.length; i++) {
    const at = (next + i) % list.length
    if (used(list[at]!)) continue
    w.s.turns[kind] = (at + 1) % list.length
    return list[at]!
  }
  // What only stays for a while makes room, the oldest first: shots, splashes and pieces.
  const oldest = w.s.things.find(t => t.kind === kind && t.spawned && (t.until !== null || t.flight)) ?? w.s.people.find(p => p.kind === kind && p.spawned && p.until !== null)
  if (oldest) {
    if ("home" in oldest) removeThing(w, oldest)
    else removePerson(w, oldest)
    return oldest.slot
  }
  throw new Refusal(`there are ${list.length} spawned ${kind} already, which is the most that there can be`, { at: `kinds/${kind}`, example: `most: ${Math.max(list.length * 2, 8)} in kinds/${kind}.ts, or seconds: 10 where they are spawned, so that they go by themselves, or remove() for those that are done` })
}

function nameFor(w: World, kind: string, wanted: string | undefined): string {
  if (wanted !== undefined) {
    const bad = badName(wanted)
    if (bad) throw bad
    if (w.thing(wanted) || w.person(wanted)) throw new Refusal(`there is something named "${wanted}" already`, { example: `leave the name out, and it is called ${kind}_1, ${kind}_2 and so on` })
    return wanted
  }
  let n = w.s.named[kind] ?? 0
  do n++; while (w.thing(`${kind}_${n}`) || w.person(`${kind}_${n}`))
  w.s.named[kind] = n
  return `${kind}_${n}`
}

/** The heading that a `facing` means for something at a point, or nothing when only relations can tell. */
function headingFor(w: World, at: V3, facing: string | number | undefined): number {
  if (facing === undefined) return 0
  if (typeof facing === "number") return facing * RADIANS
  const side = ["north", "east", "south", "west"].indexOf(facing)
  return side >= 0 ? side * Math.PI / 2 : headingTo(at, w.point(facing))
}

/** Meters that a new character keeps from others. */
const APART = 0.7
/** Tries to find a free place in an area. */
const TRIES = 60

/** Whether someone can stand there: open ground, with nothing and nobody on it. */
function standsFree(w: World, x: number, z: number, near: number): V3 | null {
  const y = host.open(x, z)
  if (y === null || Math.abs(y - near) > 1.2) return null
  const at: V3 = [x, y, z]
  if ([w.s.player, ...w.s.people].some(p => flat(p.at, at) < APART && Math.abs(p.at[1] - y) < 1.5)) return null
  return host.overlaps({ at: [x, y + 0.95, z], half: [0.2, 0.85, 0.2], turn: 0 }).length ? null : at
}
/** The free place nearest to a point where someone can stand. */
function standNear(w: World, at: V3): V3 | null {
  for (let ring = 0; ring < 5; ring++) for (let k = 0; k < (ring ? 6 + ring * 2 : 1); k++) {
    const turn = (k / (6 + ring * 2)) * 2 * Math.PI
    const to = standsFree(w, at[0] + Math.sin(turn) * ring * 0.55, at[2] - Math.cos(turn) * ring * 0.55, at[1])
    if (to) return to
  }
  return null
}

/** Whether a rule tells more than an area or a point, so that the relations of the place have to work it out. */
const isRelated = (where: SpawnDef): boolean => ["on", "against", "corner", "next_to", "fills", "side", "gap", "height", "shift"].some(k => where[k] !== undefined)

/** Where something new goes. */
function placeFor(w: World, name: string, kind: string, where: SpawnDef, isPerson: boolean): { at: V3; turn: Q4 } {
  if (typeof where.in === "string" && !isRelated(where)) {
    // Another place each time, for those who come in waves.
    const area = where.in
    if (!w.map.at(area)) throw unknown("area", area, w.map.spots().filter(s => !s.includes(".")))
    const [wide, tall, deep] = isPerson ? [0.4, 1.7, 0.4] : w.map.sizeOf(w.spares.models[kind] ?? kind)
    for (let i = 0; i < TRIES; i++) {
      const p = w.map.anywhere(area, () => w.random())
      const at = p && standsFree(w, p[0], p[2], p[1])
      if (!at) continue
      const heading = where.facing === undefined ? (isPerson ? headingTo(at, w.map.at(area)!) : w.random() * 2 * Math.PI) : headingFor(w, at, where.facing)
      if (!isPerson && host.overlaps({ at: [at[0], at[1] + tall / 2 + 0.02, at[2]], half: [wide / 2, tall / 2, deep / 2], turn: heading }).length) continue
      return { at, turn: byHeading(heading) }
    }
    throw new Refusal(`there is no room for one more ${kind} in ${area}`, { example: `remove() some that are done, or spawn it in another area` })
  }
  if (where.at !== undefined && !isRelated(where)) {
    const to = typeof where.at === "string" ? w.point(where.at) : where.at
    if (isPerson) {
      const at = standNear(w, to)
      if (!at) throw new Refusal(`nobody can stand within 2 m of ${typeof where.at === "string" ? where.at : JSON.stringify(to)}`, { example: 'world.spawn("guard", { in: "yard" })' })
      return { at, turn: byHeading(headingFor(w, at, where.facing)) }
    }
    if (typeof where.at !== "string") return { at: [...to] as V3, turn: where.turn ?? (where.up ? upright(where.up, headingFor(w, to, where.facing)) : byHeading(headingFor(w, to, where.facing))) }
  }
  const { state: _, name: __, speed: ___, seconds: ____, up: _____, patrol: ______, wait: _______, items: ________, ...relations } = where
  return w.map.resolve(name, kind, relations)
}
/** The turn of something whose top looks along `up`, turned around that by a heading. */
export function upright(up: V3, heading = 0): Q4 {
  const [x, y, z] = unit(up)
  // From straight up to there, around the axis that is square to both.
  const q: Q4 = y < -0.9999 ? [1, 0, 0, 0] : [z, 0, -x, 1 + y]
  const n = Math.hypot(...q)
  return times(q.map(v => v / n) as Q4, byHeading(heading))
}

/** Brings something new into the world. Returns what rules get of it. */
export function spawn(w: World, kind: string, where: SpawnDef): any {
  const thing = w.files.kinds.get(kind)
  const role = w.files.characters.get(kind)
  if (!thing && !role) throw unknown("kind", kind, [...w.files.kinds.keys(), ...w.files.characters.keys()])
  const list = (thing ? w.spares.things : w.spares.people)[kind]
  if (!list) throw new Refusal(`${kind} can't be spawned here, since nothing was made ready for it when the place was loaded`, { example: `world.spawn("${kind}", { at: "yard" }) with the name of the kind in quotes, in the file that does it` })
  if (where === null || typeof where !== "object") throw new Refusal(`spawn needs to know where`, { example: `world.spawn("${kind}", { at: self.at })` })
  const slot = free(w, kind, list, n => (thing ? w.slots : w.roles)[n] !== undefined)
  const name = nameFor(w, kind, where.name)
  const { at, turn } = placeFor(w, name, kind, where, !thing)
  const x = thing ? newThing(w, kind, thing, slot, name, at, turn, where) : newPerson(w, kind, slot, name, at, headingOf(turn), where)
  if (where.name !== undefined || kind !== FLASH) w.tale(`${kind} spawned`, `${name} is there`)
  w.tell(x, "start")
  if (thing && !(x as ThingState).gone) w.pose(x as ThingState)
  return w.shapeOf(x)
}

function newThing(w: World, kind: string, def: KindDef, slot: number, name: string, at: V3, turn: Q4, where: SpawnDef): ThingState {
  const model = w.spares.models[kind]!
  const t: ThingState = {
    name, kind, state: { ...cloned(def.state ?? {}), ...cloned(where.state ?? {}) }, home: { at: [...at], turn: [...turn] }, placed: [...at], track: null, held: 0, at: [...at], turn: [...turn], pose: freshPose(), shown: true, gone: false, holder: null,
    model, lit: true, effect: null, copies: {}, showed: {}, slot, spawned: true, until: where.seconds === undefined ? null : w.s.time + where.seconds, flight: null, stuck: null, ...freshCloth(def, w.files.garments),
  }
  host.model(slot, model)
  w.enter(t)
  w.place(t, at, turn)
  if (where.speed) w.push(t, where.speed)
  return t
}
function newPerson(w: World, kind: string, slot: number, name: string, at: V3, heading: number, where: SpawnDef): PersonState {
  const p: PersonState = {
    name, kind, state: { ...cloned(w.files.characters.get(kind)!.state ?? {}), ...cloned(where.state ?? {}) }, at: [...at], heading, speed: 0, side: 0, spin: 0, sneaks: false, posture: "stands", seat: null, act: null, stance: null, loops: [], items: [], task: resting(w.s.time),
    route: { spots: [...where.patrol ?? []], wait: where.wait ?? 2 }, notice: 0, sees: {}, saying: null, looks: null, stride: 0, clothes: clothesOf(w.files, kind), slot, spawned: true, until: where.seconds === undefined ? null : w.s.time + where.seconds, aim: null, pushed: [0, 0, 0],
  }
  if (p.route.spots.length) p.task = { ...resting(w.s.time), name: "patrol", step: 0 }
  w.enter(p)
  bring(w, p, where.items ?? [])
  return p
}
/** Gives someone what they come with, which is something new too. The last one is in their hand. */
export function bring(w: World, p: PersonState, items: readonly string[]): void {
  for (const item of items) w.take(p, w.stateOf(spawn(w, item, { at: p.at })) as ThingState, false)
}

// --- Taking them away

/** Takes a thing out of the world. One that was spawned is gone for good. */
export function removeThing(w: World, t: ThingState): void {
  if (t.gone) return
  w.letGo(t)
  t.gone = true
  t.flight = t.stuck = null
  w.quiet(t.name)
  loosen(w, t.name)
  host.body(t.slot, 0)
  w.letBurn(t, null)
  // What came out of it stays where it was.
  if (t.spawned) for (const e of w.s.effects) if (e.thing === t.name) { e.at = offsetOf(t.turn, e.at, t.at); e.thing = null }
  w.clearCopies(t)
  if (t.spawned) w.leave(t)
}
/** Takes a character out of the world, with what they have. */
export function removePerson(w: World, p: PersonState): void {
  if (w.roles[p.slot] !== p) return
  for (const name of [...p.items, ...(p.clothes?.worn ?? []).flatMap(x => x.thing ?? [])]) { const t = w.thing(name); if (t) removeThing(w, t) }
  p.aim = p.act = p.saying = null
  w.quiet(p.name)
  loosen(w, p.name)
  w.leave(p)
  host.away(p.slot)
}
/** Takes away what had so many seconds to be there. */
export function expire(w: World): void {
  const now = w.s.time
  if (w.s.things.some(t => t.until !== null && t.until <= now)) for (const t of w.s.things.filter(t => t.until !== null && t.until <= now)) removeThing(w, t)
  if (w.s.people.some(p => p.until !== null && p.until <= now)) for (const p of w.s.people.filter(p => p.until !== null && p.until <= now)) removePerson(w, p)
}

/** Puts what was spawned in a state from before back into one that begins, after the files of the game changed. `merge` keeps
 * what both states of one kind have, and `exact` tells that the place is filled as it was then. */
export function carrySpawned(files: Files, spares: Spares, from: { things: ThingState[]; people: PersonState[] }, to: { things: ThingState[]; people: PersonState[] }, merge: (was: Record<string, Data>, now: Record<string, Data>) => void, exact = false): void {
  const used = new Set([...to.things.map(t => t.slot)]), roles = new Set(to.people.map(p => p.slot))
  // The number that it had fits when the place has the same things as then.
  const next = (list: readonly number[] | undefined, had: Set<number>, last: number): number | undefined => { const n = list?.includes(last) && !had.has(last) ? last : list?.find(x => !had.has(x)); if (n !== undefined) had.add(n); return n }
  for (const was of from.things) {
    if (!was.spawned || to.things.some(t => t.name === was.name)) continue
    const slot = next(spares.things[was.kind], used, was.slot)
    if (slot === undefined) continue
    const state = cloned(files.kinds.get(was.kind)!.state ?? {})
    merge(was.state, state)
    to.things.push({ ...was, state, slot, model: exact ? was.model : spares.models[was.kind]! })
  }
  for (const was of from.people) {
    if (!was.spawned || to.people.some(p => p.name === was.name)) continue
    const slot = next(spares.people[was.kind], roles, was.slot)
    if (slot === undefined) continue
    const state = cloned(files.characters.get(was.kind)!.state ?? {})
    merge(was.state, state)
    to.people.push({ ...was, state, slot })
  }
}
export const offsetOf = (turn: Q4, off: V3, at: V3): V3 => add(at, turned(turn, off))
