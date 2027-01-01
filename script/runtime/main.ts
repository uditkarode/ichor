/**
 * What the engine calls. Each function takes one text and returns one, as JSON where it is more than a word. The engine's
 * side is pkg/game.
 */
import { Bot, Failed, moment, watched } from "./bot.js"
import { Bots } from "./bots.js"
import type { PlayersTold, WayTold } from "./bots.js"
import { freshCamera, hasPointer, keepCamera, pointed, shownAt } from "./camera.js"
import { clothMade, clothMistakes, freshCloth, heldShapes, isCloth, isGarment, stillHeld } from "./cloth.js"
import type { ClothDef } from "./cloth.js"
import { play as playCutscene, running as filmRunning } from "./cutscene.js"
import { choose } from "./dialogue.js"
import { renderingPlan } from "./rendering.js"
import { sorted } from "./defs.js"
import type { Data, Files, KindDef, MaterialDef, ModelDef, PlaceDef, TestDef } from "./defs.js"
import { isButton } from "./buttons.js"
import { forEffects } from "./effects.js"
import { holdOf, missingFacts, SIDES, takeFacts, told as factOf } from "./facts.js"
import { saidOf, unlit } from "./handover.js"
import type { Base, Filling, HoldMade, MaterialMade, ModelMade } from "./handover.js"
import { drivesMade, factsOf, lampsOff, seatAll, takeVehicles, withWheels } from "./vehicles.js"
import { host } from "./host.js"
import type { V3 } from "./host.js"
import { add, ahead, RADIANS, scale } from "./vec.js"
import { help } from "./help.js"
import { find, listOf, ownAssets } from "./find.js"
import type { Asked } from "./find.js"
import { kernelHelp } from "./kernel_help.js"
import { topic } from "./topics.js"
import { callAgain, cloned, fits, openKernels, renewed, revived, saved, useWorld } from "./kernels.js"
import { declared } from "./names.js"
import { badName, Refusal, unknown } from "./refusal.js"
import { explainRust } from "./rust.js"
import { takeSounds } from "./recordings.js"
import { partsOf } from "./plan.js"
import { entry, places, told } from "./trace.js"
import type { Told } from "./trace.js"
import { resting } from "./people.js"
import { carrySpawned, FLASH, mostOf, NO_SPARES, sparesIn } from "./spawn.js"
import type { Spares } from "./spawn.js"
import { freshPose, inWords, keyOf, NO_SCREENS, SOFT, World } from "./world.js"
import type { Input, Arrival, PersonState, WorldState } from "./world.js"
import { isExact, keptIn, mended } from "./snapshot.js"
import type { Kept } from "./snapshot.js"
import { NO_PAD } from "./pads.js"
import { useStorage } from "./storage.js"
import { receive, useMultiplayer, type NetworkInput } from "./multiplayer.js"
import { localControl, noteLocal } from "./playtest.js"
import { flushDevices, keyboardKeys, ownKeys, readDevices, rejectUpscaling, setDevice, takenKeys, useDevices } from "./devices.js"
import type { Hardware } from "./devices.js"
import { lettersWithoutFont, Screens } from "./screens.js"
import type { Handling } from "./screens.js"
import { scenes } from "../bases/all.js"
import { knownPlaces, levelOf, scenesOf } from "./level.js"
import { fonts } from "./metrics.js"
import { explain, IMPORTS, SHAPES, UNUSED } from "./mistakes.js"
import type { Laid } from "./level.js"
import { clipsOf } from "./animals.js"
import { plainKinds, takeModels, readLibrary, takeUsed } from "./library.js"
import { readClips, wrongClips } from "./stances.js"
import { builtAs, wrongFigures } from "./figures.js"
import { wornOf } from "./worn.js"
import { canWear, clothesOf, keptClothes, wardrobes, wrongClothes } from "./clothes.js"
import type { Wardrobe } from "./clothes.js"
import type { Library } from "./library.js"

/** What stays for as long as the scripts are loaded. */
interface Loaded { files: Files; library: Library }
let loaded: Loaded | null = null
let laid: Laid | null = null
let filling: Filling | null = null
/** What was made ready for the kinds that rules spawn. */
let spares: Spares = NO_SPARES
let world: World | null = null
let playing = false
let screens: Screens | null = null
/** What the player brought to the place that is open. */
let arrival: Arrival | null = null
/** The simulation snapshot to resume in the next place. */
let coming: Kept | null = null
/** Which filling is there, to tell whether a save fits it. That takes a while for many things, and most tests never ask. */
let filled = (): string => ""
/** Whether the mouse was free in the last frame. */
let free = false
let loadProblems: Told[] = []
let rustProblems: Told[] = []
/** States of kernels that were made anew for the place that runs, in words. */
let remade: string[] = []
/** Players that play by themselves, for `ichor bots`. */
let bots: Bots | null = null
/** Seconds that they explore for when nobody says. */
const EXPLORES = 60
const laidOut = new Set<string>()
/** Where a thing is while someone carries it. */
const BELOW: [number, number, number] = [0, -60, 0]
/** How a hand has a thing of a kind, for each model that it can have. Without a `hold` the grip is empty, and no hand can have it. */
function holdsOf(k: KindDef, forms: readonly string[]): HoldMade[] {
  const { files } = game()
  return forms.map(f => { const m = f.replace(unlit(""), ""), h = holdOf(files, k, m); return { grip: h?.grip ?? "", thumb: SIDES[h?.thumb ?? "top"], palm: h?.palm ? SIDES[h.palm] : null, at: h?.at ?? null, thick: h?.thick ?? null, raised: h?.raised ?? false, rim: factOf(files, k, m, "rim") ?? 0 } })
}
const tenth = (x: number): number => Math.round(x * 10) / 10

const game = (): Loaded => { if (!loaded) throw new Refusal("no game is loaded"); return loaded }
const running = (): World => { if (!world) throw new Refusal("no place is running"); return world }

/** Takes away what would make two runs of a game differ. */
function tame(): void {
  const no = (what: string, example: string) => () => { throw new Refusal(`${what} differs from run to run. Use the world's own`, { example }) }
  Math.random = no("Math.random", "world.random()") as () => number
  const all = globalThis as unknown as Record<string, unknown>
  all["Date"] = new Proxy(function () {}, { construct: no("the clock", "world.time"), get: no("the clock", "world.time"), apply: no("the clock", "world.time") })
  delete all["performance"]
}
tame()

/** Module variables are outside the simulation and cannot be restored from a snapshot. */
function hidden(made: Record<string, unknown>): Refusal[] {
  const out: Refusal[] = []
  for (const path of Object.keys(made)) {
    const lines = host.file(`${path}.js`).split("\n")
    lines.forEach((l, i) => {
      const m = /^(?:export )?(?:let|var) (\w+)/.exec(l)
      if (m) out.push(new Refusal(`${m[1]} is a variable outside of the state, which saving and reloading lose`, { at: `${path}.js:${i + 1}`, example: `state: { ${m[1]}: 0 }` }))
    })
  }
  return out
}

/** Thin cloth of which nothing says what it is woven of, and so how much light it lets through. */
function unwoven(files: Files): Refusal[] {
  const fabricOf = (m: MaterialDef | string | undefined, deep = 8): string | undefined =>
    !m || !deep ? undefined : typeof m === "string" ? fabricOf(files.materials.get(m), deep - 1) : m.fabric ?? fabricOf(m.of, deep - 1)
  const bare = (m: unknown): boolean => typeof m === "object" && m !== null && !!(m as MaterialDef).thin && !fabricOf(m as MaterialDef)
  const parts = [...files.models].flatMap(([name, m]) => (m.parts ?? []).map(p => [name, (p as { material?: unknown }).material] as const))
  return [...files.materials, ...parts].filter(([, m]) => bare(m)).map(([name]) =>
    new Refusal("thin cloth needs a fabric, which says how much light it lets through", { at: `assets/${name}`, example: 'thin: true, fabric: "silk"' }))
}

/** The player is seen from outside, and nobody says who they are. */
function missingFigure(files: Files, library: Library): Refusal[] {
  const { figure, view = "eyes" } = files.game.player ?? {}
  if (figure !== undefined) return []
  const seen = view !== "eyes" || [...files.places.values()].some(p => ((p as { view?: string }).view ?? "eyes") !== "eyes")
  if (!seen) return []
  return [new Refusal("the player is seen from outside, and game.ts does not say who they are: with `figure`", { at: "game.ts", valid: [...library.figures, "none"], example: `player: { figure: "${library.figures[0] ?? "none"}" }` })]
}

/** What the types can't tell about a game. */
function wrong(files: Files): Refusal[] {
  const out: Refusal[] = []
  const main = [...files.texts].filter(([, t]) => t.main).map(([n]) => n)
  if (files.texts.size && main.length !== 1) out.push(new Refusal(main.length ? `the files ${main.map(n => `texts/${n}.ts`).join(" and ")} both begin with texts(...). One of them says which texts there are, and the others are a translation(...) of it` : "no file in texts/ begins with texts(...), which says which texts there are", { at: `texts/${main[1] ?? [...files.texts.keys()][0]!}.ts`, example: "export default translation({ ... })" }))
  else for (const [name, t] of files.texts) {
    const all = files.texts.get(main[0]!)!.all, missing = Object.keys(all).filter(k => !(k in t.all)), odd = Object.keys(t.all).filter(k => !(k in all))
    if (missing.length) out.push(new Refusal(`the language ${name} lacks ${missing.join(", ")}`, { at: `texts/${name}.ts`, example: `${missing[0]!}: ${typeof all[missing[0]!] === "string" ? JSON.stringify(all[missing[0]!]) : "(...) => `...`"}` }))
    if (odd.length) out.push(new Refusal(`${odd.join(", ")} in the language ${name} is not in texts/${main[0]!}.ts`, { at: `texts/${name}.ts`, valid: Object.keys(all) }))
  }
  if (files.places.size && !files.places.has(files.game.first)) out.push(new Refusal(`game.ts begins with the place "${files.game.first}", which is not there`, { at: "game.ts", valid: [...files.places.keys()] }))
  for (const [name, all] of Object.entries(ownKeys(files))) if (!all.some(k => !isButton(k))) out.push(new Refusal(`${name} is on no key, so that only someone with a gamepad has it`, { at: "game.ts", example: `keys: { ${name}: ["f", "${all[0] ?? "right_trigger"}"] }` }))
  for (const [name, k] of files.kinds) out.push(...clothMistakes(name, k, files))
  out.push(...unwoven(files))
  for (const name of files.kinds.keys()) if (files.characters.has(name)) out.push(new Refusal(`two files have the name ${name}`, { at: `kinds/${name}` }))
  const named = (name: string, at: () => string): void => { const bad = badName(name); if (bad) out.push(new Refusal(bad.why, { ...bad.more, at: at() })) }
  for (const [name, k] of [...files.kinds, ...files.characters]) if (!files.plain.has(name)) for (const n of [name, ...k.names ?? []]) named(n, () => `kinds/${name}.ts`)
  for (const [place, p] of files.places) for (const part of ["things", "areas"] as const) for (const name of Object.keys(p[part] ?? {})) named(name, () => entry(`places/${place}.js`, `${part}.${name}`))
  return out
}

/** What `try` found so far. */
interface Found { cutscene?: string; shot?: number; test?: string; /** For a place that no test is about. */ place?: string; step?: string; second?: number; happened?: string[] }
interface AllFound<T> { failed: (Told & Found)[]; passed: string[]; proven: T; filmed: T; log: Record<string, string[]>; took: Record<string, number> }
const found: AllFound<Set<string>> & { began: number; unread: string[] } = { failed: [], passed: [], proven: new Set(), filmed: new Set(), log: {}, took: {}, began: 0, unread: [] }
/** The same as text, for the process that this one helps. */
type Part = AllFound<string[]> & { places: string[] }
/** Milliseconds that a test counts for before it was ever played, those that a helper has to save to be worth its start, and those from which on the answer tells how long one took. */
const [UNPLAYED, WORTH, SLOW] = [4000, 4000, 10000]
/** Mistakes in one answer, and fields in model files that nothing reads. The rest is counted. */
const [MOST_FAILED, MOST_UNREAD] = [12, 12]
/** How many lines of what happened are told of a test that failed, and of the live game. */
const HAPPENED = 14
/** What each kind of character and the player can wear in the place that was filled last. */
let ready: Record<string, Wardrobe> = {}
/** When the live game was last asked about. */
let asked_at = -1

/** Whether a word is the name of a type as it is written, such as Camera, while `camera` is a topic. */
const isType = (word: string, types: string): boolean => /^[A-Z]\w*$/.test(word) && (types.includes(`interface ${word} `) || types.includes(`interface ${word}<`) || types.includes(`type ${word} =`))

const calls: Record<string, (text: string) => unknown> = {
  /** Reads the Rust files of a game before all others. Returns the files to compile, and the types and the code for its rules. */
  engine_kernels(text: string) {
    const { problems, files, ...made } = openKernels(JSON.parse(text))
    return problems.length ? { ok: false, failed: problems.map(told) } : { ...made, names: files.map(f => f.name) }
  },
  /** What the Rust compiler found wrong. It counts as a problem of the load. */
  engine_rust(text: string) { rustProblems = explainRust(text).map(told); return undefined },
  /** Runs a call of a kernel again that was written down. */
  engine_call_again(text: string) { return plain(callAgain(text)) },

  /** Reads what the files export. Returns the names as types, and what is wrong. */
  engine_load(text: string) {
    const made = (globalThis as unknown as { files_of_game: Record<string, unknown> }).files_of_game
    const library = readLibrary()
    const { files, problems } = sorted(made)
    files.clips = readClips()
    files.animals = library.animals
    files.people = library.people
    files.garments = library.garments
    files.bodies = library.bodies
    problems.push(...takeModels(files, library))
    plainKinds(files, library)
    // Something that is aimed gives light when it shoots.
    if ([...files.kinds.values()].some(k => k.aim)) {
      const own = files.kinds.get(FLASH)
      if (!own) files.plain.add(FLASH)
      files.kinds.set(FLASH, { model: FLASH, body: "thin", most: 6, ...own })
    }
    takeUsed(files, library)
    problems.push(...takeFacts(files))
    problems.push(...takeVehicles(files))
    loaded = { files, library }
    problems.push(...wrongFigures(files, library), ...wrongClips(), ...takeSounds(files, library.sounds), ...hidden(made), ...wrong(files), ...wrongClothes(files, library), ...missingFigure(files, library), ...missingFacts(files))
    const rendering = renderingPlan(files.game.rendering, text)
    loadProblems = [...rustProblems, ...problems.map(told)]
    const known = knownPlaces(files)
    return {
      names: declared(files, { ...known, spawned: [...files.kinds.keys(), ...files.characters.keys()].filter(k => !files.plain.has(k) && mostOf(files, k) !== undefined), models: Object.keys(library.models), figures: library.figures, garments: Object.keys(library.garments), grips: [...new Set(Object.values(library.garments).flatMap(g => g.grips ?? []))].sort(), clips: [...files.clips.keys()], animalClips: clipsOf(library.animals) }),
      problems: loadProblems,
      rendering, light: files.game.light, title: files.game.title, first: files.game.first, places: [...files.places.keys()],
      tests: [...files.tests].map(([name, t]) => ({ name, place: t.place })),
    }
  },

  /** The scene that a place stands on. */
  engine_base(name: string): Base { return { ...(laid = levelOf(game().files, name)).base, materials: materialsMade(game().files) } },

  /** Takes over what comes along from a saved state: to the place that it goes on to, or to the same one after a change of the files. Without a state the player comes with nothing. */
  engine_bring(text: string) {
    coming = null
    if (!text) { arrival = null; return undefined }
    const was = revived(JSON.parse(text) as WorldState)
    if (was.next?.snapshot !== undefined) {
      coming = keptIn(was.next.snapshot)
      arrival = coming.state.arrival
      // Reuse the existing scene when the snapshot matches its layout.
      return coming.filling === filled() ? { stays: true } : undefined
    }
    arrival = was.next && !was.next.anew ? { shared: was.shared, items: was.player.items.flatMap(n => was.things.find(t => t.name === n) ?? []), at: was.next.at ?? null } : was.arrival
    return undefined
  },

  /** Works out where all things are, with questions about the scene. */
  engine_fill(name: string) {
    const { files, library } = game()
    const problems: Refusal[] = []
    const placed = laid!.fill(library.models, problems)
    const def = files.places.get(name)!
    const things: Filling["things"] = []
    const people: Filling["people"] = []
    ready = wardrobes(files)
    const dressed = (kind: string): { wardrobe?: Wardrobe } => (canWear(ready[kind]) ? { wardrobe: ready[kind]! } : {})
    const models = new Set<string>()
    for (const t of arrival?.items ?? []) {
      const kind = files.kinds.get(t.kind)
      if (!kind) continue
      models.add(t.model)
      const forms = formsOf(t.kind, t.model)
      things.push({ name: t.name, kind: t.kind, model: t.model, body: kind.body ?? "still", weight: kind.weight ?? null, made_of: kind.made_of ?? null, holds: holdsOf(kind, forms), worn: wornOf(kind), at: BELOW, turn: [0, 0, 0, 1], shown: true, forms })
    }
    for (const [n, p] of Object.entries(def.things)) {
      const at = placed.get(n)
      // The player has it already.
      if (!at || things.some(t => t.name === n)) continue
      const kind = files.kinds.get(p.put)
      if (!kind) { people.push({ name: n, kind: p.put, figure: files.characters.get(p.put)!.figure, tall: builtAs(files, files.characters.get(p.put)!.figure).height, at: at.at, heading: at.heading, ...dressed(p.put) }); continue }
      const model = modelName(p.put, kind.model), forms = formsOf(p.put, model)
      models.add(model)
      things.push({ name: n, kind: p.put, model, body: kind.body ?? "still", weight: kind.weight ?? null, made_of: kind.made_of ?? null, holds: holdsOf(kind, forms), worn: wornOf(kind), at: at.at, turn: at.turn, shown: true, forms, ...drivesOf(kind) })
    }
    spares = { things: {}, people: {}, models: {} }
    for (const [kind, most] of sparesIn(files, name)) {
      const k = files.kinds.get(kind), at = Array.from({ length: most }, (_, i) => (k ? things : people).length + i)
      const model = k ? modelName(kind, k.model) : ""
      ;(k ? spares.things : spares.people)[kind] = at
      if (k) { spares.models[kind] = model; models.add(model) }
      for (let i = 0; i < most; i++) {
        if (k) things.push({ name: `${kind} spare ${i}`, kind, model, spare: true, body: k.body ?? "still", weight: k.weight ?? null, made_of: k.made_of ?? null, holds: holdsOf(k, formsOf(kind, model)), worn: wornOf(k), at: BELOW, turn: [0, 0, 0, 1], shown: true, forms: formsOf(kind, model), ...drivesOf(k) })
        else people.push({ name: `${kind} spare ${i}`, kind, figure: files.characters.get(kind)!.figure, tall: builtAs(files, files.characters.get(kind)!.figure).height, at: laid!.start.at, heading: 0, spare: true, ...dressed(kind) })
      }
    }
    const all = new Set(things.flatMap(t => t.forms))
    for (const m of all) models.add(m)
    const copied = new Set(things.flatMap(t => files.kinds.get(t.kind)!.shows ?? []).filter(isModel))
    for (const m of copied) models.add(m)
    const { figure } = files.game.player ?? {}
    const plain = (m: string): ModelMade => (m.startsWith("box of ") ? boxMade(files, m) : m.startsWith("cloth of ") ? clothMade(m, files.kinds.get(m.slice(9))!.model as ClothDef, files.garments) : modelMade(files.models.get(m) ?? library.parts.get(m), m, library.models[m]!))
    const drivers = new Map([...files.kinds].flatMap(([n, k]) => (k.drives ? [[modelName(n, k.model), k] as const] : [])))
    const made = (m: string): ModelMade => { const k = drivers.get(m), x = plain(m), f = k && factsOf(k); return f ? withWheels(x, f, m.startsWith("box of ")) : x }
    const lit = [...models].filter(m => !m.endsWith(unlit("")))
    filling = { models: [...lit.map(made), ...lit.filter(m => all.has(unlit(m))).map(m => ({ ...made(m), name: unlit(m), off: m }))], copied: [...copied], things, people, player: figure === undefined || figure === "none" ? null : figure }
    if (canWear(ready["player"])) filling.player_wardrobe = ready["player"]!
    filled = once(() => mark(`${name} ${JSON.stringify([things, people])}`))
    if (files.game.effects) {
      const { models: more, pieces, glows } = forEffects()
      filling = { ...filling, glows, copied: [...copied, ...pieces], models: [...filling.models, ...more] }
    }
    laid!.count(things.filter(t => !t.spare).map(t => t.name))
    laidOut.add(name)
    found.failed.push(...problems.map(told))
    return { filling, problems: problems.map(told) }
  },

  /** The plan of the place that was filled last, for a person or an agent to look at: what to answer, and the parts of its picture. */
  engine_plan(text: string) {
    const { wide, high, areas } = JSON.parse(text) as { wide: number; high: number; areas: string[] }
    const valid = laid!.areas, odd = areas.find(a => !valid.includes(a))
    if (odd !== undefined) throw new Refusal(`${laid!.name} has no area ${odd}`, { valid })
    const made = laid!.plan({ wide, high, ...(areas.length ? { areas } : {}) })
    return { answer: { ok: !found.failed.length, ...(found.failed.length ? { failed: found.failed } : {}), plan: made.text.split("\n") }, parts: partsOf(made.shapes, fonts.sans.normal) }
  },

  /** Let the game choose startup options before the renderer is created. */
  engine_display() {
    useStorage(host.storageEnabled())
    return game().files.game.display?.() ?? {}
  },

  /** Begins the place anew. */
  engine_begin(text: string) {
    const { seed, keep, anew, person } = JSON.parse(text || "{}") as { seed?: number; keep?: WorldState; anew?: boolean; person?: Hardware }
    world = begin(seed ?? 1, keep ?? null, anew || keep ? null : coming, person ?? null)
    screens = new Screens(game().files)
    world.show()
    world.size = [1920, 1080]
    world.film(0)
    screens.update(world)
    free = false
    host.mouse(false)
    return { problems: takeProblems(world), turn: [world.s.player.heading, world.s.player.pitch], behind: world.shoulder, ...(remade.length ? { remade } : {}) }
  },

  /** The graphics card can’t do the upscaling that the player chose, and the engine traces the size before again. */
  engine_no_room() {
    rejectUpscaling()
    flushDevices()
    return undefined
  },

  /** Shows the screens of a place that just began, in the size of the picture. */
  engine_paint(text: string) {
    const size = JSON.parse(text) as [number, number]
    screens!.resize(...size)
    running().size = size
    screens!.update(running())
    return shown(running(), false)
  },

  engine_local(text: string) {
    return localControl(text, game().files.game.title, running().s.shared)
  },

  /** One frame of the live game. The engine gives the keys that went down as they are called on the keyboard. */
  engine_tick(text: string) {
    const w = running()
    const i = JSON.parse(text) as Input & Handling & { size: [number, number]; network?: NetworkInput[]; networkNow?: number; pressed?: string; put?: string | V3; look?: string; change?: Record<string, string> }
    // What `ichor do click`, `ichor do put`, `ichor do look` and `ichor do set` did between two frames.
    if (i.pressed !== undefined) {
      const what = i.pressed
      const x = screens!.buttons().includes(what) || !hasPointer(w) ? null : w.meant(what) ? w.middle(what) : w.map.at(what)
      if (!x) { screens!.click(w, what); return undefined }
      const at = shownAt(w, x)
      if (!at) throw new Refusal(`${what} is out of the picture`)
      if (w.meant(what) && pointed(w, ...at).over !== what) throw new Refusal(`${pointed(w, ...at).over ?? "something of the scene"} is in front of ${what} in the picture`)
      w.step({ ...i, dt: 1 / 60, yaw: w.s.player.heading, pitch: 0, ahead: 0, side: 0, run: false, sneak: false, jump: false, use: false, throw: false, keys: [], pointer: at, click: true })
      return shown(w, true)
    }
    if (i.change !== undefined) {
      for (const [path, text] of Object.entries(i.change)) {
        let value: Data = text
        // A text needs no quotes.
        try { value = JSON.parse(text) as Data } catch { /* It is a text. */ }
        w.change(path, value)
      }
      return shown(w, true)
    }
    if (i.look !== undefined) { w.playerFace.lookAt(i.look); return shown(w, true) }
    if (i.put !== undefined) {
      const x = typeof i.put === "string" && (w.thing(i.put) ?? w.person(i.put)) ? i.put : null
      const who = x === null ? undefined : w.person(x)
      if (who) putBefore(w, who)
      else w.playerFace.put(i.put)
      if (x) w.playerFace.lookAt(x)
      w.s.camera.jumps = true
      w.film(0)
      return shown(w, true)
    }
    const { files } = game(), own = keyboardKeys(files), taken = takenKeys(files)
    readDevices(i)
    if (i.network || i.networkNow !== undefined) receive(i.network ?? [], i.networkNow ?? 0, event => {
      noteLocal(event)
      w.call("game.network", files.game.network, { event })
    })
    /** The game's own actions that are on some of these keys. */
    const actionsOn = (keys: readonly string[]): string[] => (keys.length ? Object.keys(own).filter(name => own[name]!.some(k => keys.includes(k))) : [])
    const pressed = i.keys
    const down = i.down ?? []
    i.keyboard = pressed.length > 0 || !!i.raw?.length || i.click || i.mouse[0] !== 0 || i.mouse[1] !== 0
    i.escape = pressed.includes("escape")
    i.brake = down.includes("space")
    i.keys = actionsOn(pressed)
    i.down = actionsOn(down)
    // A click that the game has a use for is that alone.
    if (taken.includes("click")) i.use = i.use && pressed.includes("e")
    screens!.resize(...i.size)
    w.size = i.size
    const { talk, cutscene, stage } = w.s
    // A pointer over the world leaves the keys to the player, and what no button takes is a click at the world.
    const over = hasPointer(w) && !w.s.screens.paused && !talk && stage === "play"
    const { click } = i
    i.click = click && !cutscene && !w.s.screens.paused
    if (free) {
      // The keys belong to a text that someone types, and to modal screens.
      const modal = w.s.screens.modal !== null
      if (i.pointer) screens!.pointAt(w, i.pointer, false)
      // A key that leaves a screen is for that screen alone.
      if (w.s.screens.paused) i.use = i.throw = i.jump = false
      if (screens!.types() || modal) i.keys = []
      if (screens!.handle(w, { ...i, click, keys: modal ? pressed : over ? [] : pressed.filter(k => !taken.includes(k)) })) {
        // Nor does it do what the game has on the mouse.
        i.click = false
        if (!modal) i.keys = actionsOn(pressed.filter(k => k !== "click"))
      }
      i.pointer = screens!.mouse
      if (click && !holdsUse(pressed)) i.use = false
    }
    if (w.s.screens.paused) i.skip = false
    else if (cutscene) i.skip = i.jump
    else if (talk?.chooses) { for (const k of pressed) if (/^[1-9]$/.test(k)) choose(w, Number(k) - 1) }
    else if (talk) i.skip = i.jump || i.use || click
    const plays = !w.s.screens.paused && w.s.stage === "play"
    const again = moment(w, screens!, i)
    return shown(w, again || i.looked === true || (plays && w.turned(i)))
  },

  /** Models by their names, as the engine makes them. */
  engine_models(text: string) {
    const { files, library } = loaded ?? { files: null, library: readLibrary() }
    const names = JSON.parse(text) as string[]
    for (const n of names) if (!files?.models.has(n) && !(n in library.models)) throw unknown("model", n, [...(files?.models.keys() ?? []), ...Object.keys(library.models)])
    return { materials: files ? materialsMade(files) : [], models: names.map(n => modelMade(files?.models.get(n) ?? library.parts.get(n), n, library.models[n]!)) }
  },

  /** What there is to know about a word. */
  engine_help(text: string) {
    const { word, types, names, kernels } = JSON.parse(text) as { word: string; types: string; names: string; kernels: Record<string, string> }
    const own = ownAssets()
    const known = listOf(word, own) ?? kernelHelp(word, kernels) ?? (isType(word, types) ? null : topic(word, readLibrary(), loaded ? scenesOf(loaded.files) : scenes)) ?? help(word, types, names)
    if ((known as { ok: boolean }).ok) return known
    // Many words that are asked about are things.
    const { here } = find({ words: word, want: "model", size: null, list: "" }, own), first = here.list[0]
    if (!first || !here.sure) return known
    return {
      ok: true, about: `"${word}" is no word of the rules, but there are models of it`, models: here.list.map(c => `${c.id}${c.size ? ` ${c.size.map(x => Number(x.toPrecision(2))).join("x")}` : ""}`),
      in_a_place: `${first.id}: put("${first.id}", { ... })`, with_rules: `kinds/${first.id}.ts: export default kind({ model: "${first.id}", ... })`, more: `ichor find "${word}" looks at Poly Haven too`,
    }
  },

  /** What fits a few words, for `ichor make`. */
  engine_find(text: string) { return find(JSON.parse(text) as Asked, ownAssets()) },

  /** Optional credits for the game's models, materials and scenes. */
  engine_credits() {
    const { files } = game()
    const lines: string[] = []
    for (const [name, m] of files.models) if (!m.placeholder && m.credit) lines.push(`${name}: ${m.credit}`)
    for (const [name, m] of files.materials) if (m.credit) lines.push(`${name}: ${m.credit}`)
    for (const [name, b] of files.bases) if (b.credit) lines.push(`${name}: ${b.credit}`)
    return lines.join("\n")
  },

  /** The game on one screen. */
  engine_brief(text: string) {
    const { about, last, done, marks } = JSON.parse(text) as { about: string; last: string; done: string[]; marks: { mark: number; now: Now }[] }
    const { files } = game()
    const state = (d: object | undefined): string => Object.entries(d ?? {}).map(([k, v]) => `${k}=${JSON.stringify(v)}`).join(" ")
    const rules = (d: { on?: object; events?: object }): string => [...Object.keys(d.on ?? {}), ...Object.keys(d.events ?? {})].join(" ")
    const line = (...parts: string[]): string => parts.filter(Boolean).join(" | ")
    const result = last ? (JSON.parse(last) as Record<string, unknown>) : null
    return {
      ok: true, title: files.game.title, about,
      ...(files.game.state ? { state: state(files.game.state) } : {}),
      places: Object.fromEntries([...files.places].map(([n, p]) => [n, line(`base ${p.base ?? "none"}`, `areas ${Object.keys(p.areas ?? {}).join(" ") || "none of its own"}`, `things ${Object.entries(p.things).map(([k, v]) => (k === v.put ? k : `${k}:${v.put}`)).join(" ")}`, p.goal ? "has a goal" : "no goal")])),
      kinds: Object.fromEntries([...files.kinds].filter(([n]) => !files.plain.has(n)).map(([n, k]) => [n, line(typeof k.model === "string" ? `model ${k.model}` : isGarment(k.model) ? `the garment ${k.model.garment} for ${k.model.figure}` : isCloth(k.model) ? `a cloth of ${k.model.cloth.join("x")} m, ${k.model.fabric}` : "a plain box", state(k.state), rules(k))])),
      characters: Object.fromEntries([...files.characters].map(([n, k]) => [n, line(`figure ${k.figure}`, state(k.state), rules(k))])),
      screens: [...files.screens.keys()], ...(files.cutscenes.size ? { cutscenes: [...files.cutscenes.keys()] } : {}), ...(files.dialogues.size ? { dialogues: [...files.dialogues.keys()] } : {}), models: [...files.models.keys()], tests: [...files.tests.keys()],
      last_try: result ?? "never", done,
      ...(marks.length ? {
        marks: marks.map(({ mark, now: { place, time, player, happened } }) => ({ mark, place, second: time, in: player.area, picture: `out/marks/${mark}.png`, happened: happened?.slice(-4) ?? [] })),
        about_marks: "The human pressed M at these moments because something is wrong there. ichor run mark=1 'CODE' runs code at that moment, ichor do replay mark=1 last=8 pictures=6 shows the seconds before it, and ichor done \"SENTENCE\" mark=1 takes it off the list",
      } : {}),
      ...(loadProblems.length ? { problems: loadProblems } : {}),
    }
  },

  /** Plays a test or what a bot did. Returns how it went. With the `size` of a picture someone watches, and each tick waits until it is drawn. */
  engine_replay(text: string) {
    const { name, seed, seconds, place, size } = JSON.parse(text) as { name: string; seed: number; seconds?: number; place?: string; size?: [number, number] }
    const { files } = game()
    const plays = (f: () => void): void => size ? watched((w, s, i) => {
      screens = s
      screens.resize(...size)
      shown(w, false)
      if (!host.frame(i.yaw, i.pitch)) throw new Failed("someone who watched the test has seen enough")
    }, f) : f()
    const def = files.tests.get(name)
    if (!def && name === "bots") {
      if (place !== undefined && place !== laid!.name) throw new Refusal(`the bots played in the place ${place}, and ${laid!.name} is open`, { example: `ichor play place=${place}` })
      const all = botsHere(seconds ?? EXPLORES)
      let p: ReturnType<Bots["run"]> | null = null
      plays(() => { p = all.run(seed) })
      return { ticks: p!.ticks, passed: !p!.troubles.length }
    }
    if (!def) throw unknown("test", name, [...files.tests.keys(), "bots"])
    if (def.place !== laid!.name) throw new Refusal(`the test ${name} is about the place ${def.place}, and ${laid!.name} is open`, { example: `ichor play place=${def.place}` })
    let went: ReturnType<typeof playTest> | null = null
    plays(() => { went = playTest(def, seed) })
    const { error, bot } = went!
    return { ticks: bot.ticks, passed: error === null, ...(error === null ? {} : { failed: { step: bot.step, ...told(error) } }) }
  },

  /** Begins a cutscene in the live game, or tells how far the one is that runs, for strips. */
  engine_film(text: string) {
    const w = running()
    if (text) { if (!game().files.cutscenes.has(text)) throw unknown("cutscene", text, [...game().files.cutscenes.keys()]); playCutscene(w, text); w.film(0); return undefined }
    const now = filmRunning(w)
    return { ...(now ?? { shot: 0, since: 0, seconds: 0, moves: false }), wrong: w.unframed }
  },
  /** The places that have a cutscene which no test played. */
  engine_unfilmed() { return [...new Set([...game().files.cutscenes].filter(([name]) => !found.filmed.has(name)).map(([, def]) => def.place))] },
  /** Plays the cutscenes of the place that is open which no test played, to look at their cameras. */
  engine_cutscenes() {
    for (const [name, def] of game().files.cutscenes) {
      if (def.place !== laid!.name || found.filmed.has(name)) continue
      const w = (world = begin(1, null))
      const bot = new Bot(w, game().files, { place: def.place, within: 900, play() {} }, new Screens(game().files))
      try { playCutscene(w, name); bot.watch() } catch (error) { found.failed.push({ cutscene: name, ...told(error) }) }
      framing(w)
    }
    return undefined
  },

  engine_save() {
    const w = running()
    // How fast loose things are, which only the engine has.
    return saved({ ...w.s, things: w.s.things.map(t => !t.gone && !t.holder && w.kindOf(t).body === "loose" ? { ...t, falls: host.where(t.slot).speed } : t) })
  },

  /** What the rules cost in each tick since the call with "begin", in milliseconds. */
  engine_costs(text: string) {
    const { costs } = running()
    if (text === "begin") { costs.again(); return undefined }
    return costs.most(8)
  },
  /** The screens that show now as text, and what is wrong with them. */
  engine_screens() { return screens!.told(running()) },
  /** Refuses when there is no input for a text that is typed. */
  engine_types() { screens!.needInput(running()); return undefined },

  /** What goes on in the live game, for `ichor do game`. */
  engine_now() {
    const { s } = running()
    const told = now(asked_at > s.time ? -1 : asked_at)
    asked_at = s.time
    return told
  },

  /** What a mark keeps beside the inputs, and a word on the screen for whoever pressed `key`. Nothing when the game has its own use for the key. */
  engine_mark(key: string) {
    if (key && Object.values(ownKeys(game().files)).some(all => all.includes(key))) return undefined
    const told = now(-1)
    if (key) screens!.note("Marked. Now tell your agent what went wrong.")
    return told
  },

  /** Shows a line from the engine for some seconds, or takes it away when it is empty. */
  engine_note(line: string) { screens?.note(line); return undefined },

  /** Plays one test from the start of its place, or without a name one second of a place that no test is about, to find rules that fail. */
  engine_test(text: string) {
    const { name, seed } = JSON.parse(text) as { name?: string; seed?: number }
    const { files } = game(), place = laid!.name, who = name === undefined ? { place } : { test: name }
    const { error, bot, w } = playTest(name === undefined ? { place, play: ({ bot }: { bot: Bot }) => bot.wait(1) } : files.tests.get(name)!, seed ?? 1)
    if (w.logs.length) found.log[name ?? place] = w.logs.slice(-20)
    if (!w.meddled) for (const place of w.won) found.proven.add(place)
    framing(w)
    for (const p of bot.ugly) if (!found.failed.some(f => f.why === p.why)) found.failed.push({ ...who, ...p })
    for (const p of lettersWithoutFont(files)) if (!found.failed.some(f => f.why === p.why)) found.failed.push(p)
    for (const p of w.costs.slow()) if (!found.failed.some(f => f.at === p.at && f.help)) found.failed.push({ ...who, ...p })
    if (error === null) { if (name !== undefined) found.passed.push(name); return undefined }
    // A thing that found no place is told about already.
    const lost = Object.keys(files.places.get(w.s.place)!.things).filter(n => !w.thing(n) && !w.person(n)), why = told(error).why
    if (lost.some(n => why.includes(`"${n}"`))) return undefined
    found.failed.push({ ...who, step: bot.step, second: tenth(w.s.time), ...told(error), happened: w.story.told(HAPPENED) })
    return undefined
  },

  /** Notes how many milliseconds a test took. */
  engine_took(text: string) { const { name, ms } = JSON.parse(text) as { name: string; ms: number }; found.took[name] = ms; return undefined },
  /** How long each test took the last time that it was played, as a text for the next time. */
  engine_times(before: string) {
    const all = { ...(before ? JSON.parse(before) as Record<string, number> : {}), ...found.took }
    return Object.fromEntries(Object.entries(all).filter(([n]) => game().files.tests.has(n)))
  },
  /** Shares tests among processes that take about as long as each other, the longest tests first. */
  engine_shares(text: string) {
    const { tests, took, most } = JSON.parse(text) as { tests: string[]; took: string; most: number }
    const last = took ? JSON.parse(took) as Record<string, number> : {}, ms = (t: string): number => last[t] ?? UNPLAYED
    const total = tests.reduce((a, t) => a + ms(t), 0), shares = Array.from({ length: Math.max(1, Math.min(most, tests.length, 1 + Math.floor(total / WORTH))) }, () => ({ ms: 0, tests: [] as string[] }))
    for (const t of [...tests].sort((a, b) => ms(b) - ms(a))) { const least = shares.reduce((a, b) => (b.ms < a.ms ? b : a)); least.ms += ms(t); least.tests.push(t) }
    return shares.map(s => s.tests).filter((t, i) => !i || t.length)
  },
  /** What this process found, for the one that it helps. */
  engine_told(): Part { return { ...found, proven: [...found.proven], filmed: [...found.filmed], places: [...laidOut] } },
  /** Puts what a helper found to the rest. */
  engine_add(text: string) {
    const part = JSON.parse(text) as Part
    found.failed.push(...part.failed)
    found.passed.push(...part.passed)
    for (const p of part.proven) found.proven.add(p)
    for (const f of part.filmed) found.filmed.add(f)
    for (const p of part.places) laidOut.add(p)
    Object.assign(found.log, part.log)
    Object.assign(found.took, part.took)
    return undefined
  },

  /** Finds ways to the goal of the place that is open, for the bots that play it with the next calls. */
  engine_bots(text: string) { bots = botsHere((JSON.parse(text) as { seconds: number }).seconds); return undefined },
  /** Lets one bot play. Returns the seconds that it played. */
  engine_bots_run(text: string) { return Math.round(bots!.run((JSON.parse(text) as { seed: number }).seed).ticks / 60) },
  /** Tells that the call before this one never ended, with the answer that it had. */
  engine_bots_broke(text: string) {
    const { seed, answer } = JSON.parse(text) as { seed: number; answer: { failed: Told[] } }
    bots!.broke(seed, answer.failed[0]!)
    return undefined
  },
  /** The ways to the goal for a helper, and how that one gets them. */
  engine_bots_ways() { return bots!.ways_told() },
  engine_bots_know(text: string) { bots = botsHere(...(JSON.parse(text) as [number, WayTold[]])); return undefined },
  /** What the players of a helper found, and how that comes to the rest. */
  engine_bots_told() { return bots!.told() },
  engine_bots_add(text: string) { bots!.add(JSON.parse(text) as PlayersTold); return undefined },
  /** All that the bots found. The text is how many should have played, or 0 where someone asked for a number. */
  engine_bots_answer(text: string) { return bots!.answer(Number(text)) },

  /** Mistakes of the compiler and of `engine_load`, for `engine_answer`. Returns something when the tests can't be played with them. */
  engine_found(text: string) {
    const all = explain(text, game(), () => true), stops = loadProblems.length + explain(text, game(), n => !UNUSED.includes(n)).length
    found.failed.push(...loadProblems, ...all)
    return stops || undefined
  },
  /** The same for a game that is to run, which names that nothing uses are no hindrance for. */
  engine_runs(text: string) {
    found.failed.push(...loadProblems, ...explain(text, game(), n => !UNUSED.includes(n)))
    return found.failed.length ? found.failed.length : undefined
  },

  /** What nothing reads in the extras of model files. It is a mistake where the engine's own tools wrote it. */
  engine_spare(text: string) {
    for (const { file, wrong, fields, parts } of JSON.parse(text) as { file: string; wrong: boolean; fields: { field: string; of: string; known: string[] }[]; parts: string[] }[]) {
      for (const { field, of, known } of fields) {
        if (wrong) found.failed.push({ why: `nothing reads "${field}", which is in the extras of ${of}`, at: file, ...(known.length ? { valid: known } : {}) })
        else found.unread.push(`${file}: "${field}" in the extras of ${of}`)
      }
      found.unread.push(...parts.map(p => `${file}: ${p}`))
    }
    return undefined
  },

  /** All that `try` found, in the order of the tests that the text names, however many processes played them. */
  engine_answer(text: string) {
    const { files } = game()
    if (text) {
      const order = JSON.parse(text) as string[], of = (f: Found): number => (f.test === undefined ? -1 : order.indexOf(f.test)), told = new Set<string>()
      // What is wrong with a screen or a place is told once, by the first test that came to it.
      found.failed = found.failed.sort((a, b) => of(a) - of(b)).filter(f => { const key = f.step === undefined ? `${f.cutscene ?? ""} ${f.shot ?? ""} ${f.why} ${f.at ?? ""}` : f.test ?? `the place ${f.place}`; return !told.has(key) && told.add(key) })
      found.log = Object.fromEntries(Object.entries(found.log).sort(([a], [b]) => order.indexOf(a) - order.indexOf(b)))
    }
    const slow = Object.entries(found.took).filter(([, ms]) => ms > SLOW).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([n, ms]) => [n, Math.round(ms / 1000)])
    const places = [...files.places].filter(([n]) => laidOut.has(n)).map(([n, p]) => ({ place: n, goal: !p.goal ? "none" : found.proven.has(n) ? "reached by a test" : "unproven: no test gets there by itself, without changing a state, putting something somewhere or calling win" }))
    return {
      ok: !found.failed.length, passed: found.passed.length, ...(found.failed.length ? { failed: found.failed.slice(0, MOST_FAILED) } : {}),
      ...(found.failed.length > MOST_FAILED ? { more_failed: found.failed.length - MOST_FAILED } : {}),
      ...(found.unread.length ? { unread: found.unread.slice(0, MOST_UNREAD) } : {}), ...(found.unread.length > MOST_UNREAD ? { more_unread: found.unread.length - MOST_UNREAD } : {}),
      ...(places.length ? { places } : {}), ...(slow.length ? { seconds: Object.fromEntries(slow) } : {}), ...(Object.keys(found.log).length ? { log: found.log } : {}),
    }
  },

  /** Runs a piece of code against a fresh place, and returns what it returns. */
  engine_run(text: string) {
    const { seed, marked, timeout } = JSON.parse(text || "{}") as { seed?: number; marked?: boolean; timeout?: number }
    const { files } = game()
    const f = (globalThis as unknown as { code_to_run: (e: object) => unknown }).code_to_run
    // At a mark, the place that runs is the one that someone played up to there.
    const w = marked ? running() : (world = begin(seed ?? 1, null))
    if (!marked) screens = new Screens(files)
    const bot = new Bot(w, files, { place: w.s.place, ...(timeout ? { timeout } : {}), play() {} }, screens!)
    try {
      const result = f({ bot, world: w.face, player: w.playerFace, level: asked(laid!) })
      const problems = [...found.failed, ...takeProblems(w)]
      return { ok: true, result: plain(result), ...(w.logs.length ? { log: w.logs.slice(-40) } : {}), ...(problems.length ? { problems } : {}) }
    } catch (e) { return { ok: false, failed: [{ step: bot.step, second: tenth(w.s.time), ...told(e), happened: w.story.told(HAPPENED) }, ...found.failed], ...(w.logs.length ? { log: w.logs.slice(-40) } : {}) } }
  },

  /** Puts the lines of the compiler into the form that all answers have. */
  /** The answer for files that could not be loaded. A wrong import is the whole reason, and other mistakes come beside how the loading ended. */
  engine_unread(text: string) {
    const { failed, mistakes } = JSON.parse(text) as { failed: { failed: Told[] }; mistakes: object }
    const told = JSON.stringify(mistakes), imports = explain(told, null, n => IMPORTS.includes(n))
    return { ok: false, failed: imports.length ? imports : [...explain(told, null, n => SHAPES.includes(n)), ...failed.failed] }
  },

  /** The place in the TypeScript for the trace of an error that ended a call. */
  engine_trace(text: string) {
    if (ended) { const t = ended; ended = null; return t }
    const { why, stack } = JSON.parse(text) as { why: string; stack: string }
    const at = places(stack)
    return { why, ...(at[0] ? { at: at[0] } : {}), ...(at[1] ? { from: at[1] } : {}) }
  },
}

/** Keeps what is wrong with the cameras of the cutscenes that a world played. */
function framing(w: World): void {
  for (const name of w.played) found.filmed.add(name)
  for (const p of w.unframed) if (!found.failed.some(f => f.cutscene === p.cutscene && f.shot === p.shot && f.why === p.why)) found.failed.push({ ...p, at: `cutscenes/${p.cutscene}.ts` })
}
/** Whether the use key itself went down, and not only the mouse. */
const holdsUse = (pressed: readonly string[]): boolean => pressed.includes("e")

/** The questions about a place, for code of `ichor run`. */
const asked = ({ questions: q }: Laid): object => ({
  ...q,
  fits(...args: Parameters<Laid["questions"]["fits"]>) {
    const got = q.fits(...args)
    return got instanceof Refusal ? { why: got.why, ...got.more } : { at: got.at, area: got.area }
  },
})

/** `ways` is what another process found already. */
function botsHere(seconds: number, ways?: WayTold[]): Bots {
  const all = new Bots(game().files, laid!.name, seed => (world = begin(seed, null)), seconds)
  all.prepare(ways)
  return all
}

/** The parts of `now` that `brief` tells. */
interface Now { place: string; time: number; player: { area: string | null }; happened?: string[] }

/** What goes on in the place that runs, with what happened after the second `since`. */
function now(since: number): object {
  const { s, map, story } = running()
  const happened = story.told(HAPPENED, since)
  const at = (p: number[]): number[] => p.map(x => Math.round(x * 100) / 100)
  return {
    place: s.place, time: tenth(s.time), stage: s.stage, ...(s.ending ? { ending: s.ending } : {}), state: s.shared, ...(s.music ? { music: s.music.name } : {}), ...(s.loops.length ? { sounds: s.loops.map(keyOf) } : {}),
    player: { at: at(s.player.at), area: map.areaOf(s.player.at), items: s.player.items, target: s.player.target, lit: tenth(s.player.lit) },
    characters: Object.fromEntries(s.people.map(p => [p.name, { at: at(p.at), area: map.areaOf(p.at), task: p.task.name, notice: tenth(p.notice), sees: Object.keys(p.sees), ...p.state }])),
    things: Object.fromEntries(s.things.filter(t => Object.keys(t.state).length || t.holder).map(t => [t.name, { ...t.state, ...(t.holder ? { holder: t.holder } : {}) }])),
    ...(happened.length ? { happened } : {}),
  }
}

/** Lets a bot play a test from the start of the place that is open. */
function playTest(def: TestDef, seed: number): { error: unknown; bot: Bot; w: World } {
  const { files } = game()
  const w = (world = begin(seed, null))
  const bot = new Bot(w, files, def, new Screens(files))
  try {
    const p = w.problems[0]
    if (p) throw new Failed(`the rule ${p.rule} failed`, { from: p.error })
    def.play({ bot, world: w.face, player: w.playerFace, expect(fact: boolean, why: string) { if (!fact) throw new Failed(`expected: ${why}`) } })
    return { error: null, bot, w }
    // Without any memory left, null is what is thrown.
  } catch (error) { return { error: error ?? new Failed("the test uses up all memory"), bot, w } }
}

const takeProblems = (w: World): (Told & { rule: string; count: number })[] => {
  if (!w.problems.length) return []
  const out = w.problems.map(p => ({ rule: p.rule, count: p.count, ...told(p.error) }))
  w.problems = []
  return out
}

const isModel = (name: string): boolean => game().files.models.has(name) || name in game().library.models
/** The models that a thing can have: the one that it begins with, those that its kind says, and each of them with its lamps off. */
function formsOf(kind: string, first: string): string[] {
  const def = game().files.kinds.get(kind)!
  if (!def.pose && !def.drives) return [first]
  return [...new Set([first, modelName(kind, def.model), ...(def.forms ?? []).filter(isModel)])].flatMap(m => [m, unlit(m)])
}

/** What the engine has to hear of how a kind drives, when it does. */
const drivesOf = (def: KindDef): { drives?: object } => { const drives = drivesMade(def); return drives ? { drives } : {} }

/** A model that a kind describes as a box or a cloth has the kind's name. */
const modelName = (kind: string, m: KindDef["model"]): string => (typeof m === "string" ? m : isCloth(m) ? `cloth of ${kind}` : `box of ${kind}`)
function boxMade(files: Files, name: string): ModelMade {
  const m = files.kinds.get(name.slice(7))!.model as { box: [number, number, number]; color?: string }
  return { name, size: m.box, made_of: "plastic", file: null, turn: 0, parts: [{ box: m.box, round: 0.004, material: { color: m.color ?? "#9a9a96", rough: 0.7 } }] }
}
/** The materials that files in assets/ describe. */
const materialsMade = (files: Files): MaterialMade[] => [...files.materials].map(([name, m]) => ({
  name, of: m.of ?? null, pictures: m.pictures ?? null, wide: m.wide ?? null, color: m.color ?? null, rough: m.rough ?? null, metal: m.metal ?? null, fabric: m.fabric ?? null, thin: m.thin ?? false, glow: m.glow ?? null, beam: m.beam ?? null, grain: m.grain ?? null, grip: m.grip ?? null, like: m.like ?? null,
}))
/** A model as the engine makes it. One without a definition is a file of the library, with the size `size`. */
const modelMade = (def: ModelDef | undefined, name: string, size: [number, number, number]): ModelMade => ({ name, size: def?.size ?? size, file: def?.file ?? null, turn: def?.turn ?? 0, parts: def?.parts ?? null, weight: def?.weight ?? null, made_of: def?.made_of ?? null, said: saidOf(def?.materials), hidden: def?.hidden ?? [], clips: def?.clips ?? [], vessel: def?.vessel ?? false })

/**
 * The world of a place at its first moment. `keep` is a state that goes on, as after a change of the files, and `kept` a saved
 * simulation snapshot. Each headless run has an isolated storage backend.
 */
function begin(seed: number, keep: WorldState | null, kept: Kept | null = null, person: Hardware | null = null): World {
  const { files } = game()
  // Device state belongs to a session. Travel and restores only replace the simulation.
  const live = person !== null && host.storageEnabled()
  const starting = !live || !playing
  playing = live
  if (starting) {
    useStorage(live)
    useMultiplayer(live, files.game.title)
    useDevices(files, person)
  }
  const s = fresh(seed), from = kept?.state ?? (keep && revived(keep))
  if (from) carryOver(from, s, kept)
  remade = from ? [...renewed("world.state", s.shared), ...[...s.things, ...s.people].flatMap(x => renewed(x.name, x.state))] : []
  setDevice(s.pad.by)
  const w = new World(files, laid!.map, s, () => fresh(seed), spares)
  useWorld(w)
  w.figure = filling!.player
  w.wardrobes = ready
  laid!.follow(name => w.person(name)?.at ?? null, name => { const t = w.thing(name); return !!t && (t.gone || !t.shown || t.holder !== null) })
  w.capture = exact => ({
    filling: filled(), motion: exact ? host.motion() : "", heard: w.heard, heldShapes: heldShapes(w),
    moved: w.s.things.filter(t => { if (t.spawned) return false; const p = filling!.things[t.slot]!; return t.home.at.some((x, k) => x !== p.at[k]) || t.home.turn.some((x, k) => x !== p.turn[k]) }).map(t => t.name),
    speeds: Object.fromEntries(host.speeds().flatMap(({ thing, ...how }) => { const t = w.slots[thing]; return t ? [[t.name, how]] : [] })),
  })
  if (!person) w.bringBack = k => {
    arrival = k.state.arrival
    const now = fresh(seed)
    carryOver(k.state, now, k)
    w.goOnAs(now)
    goOn(w, k)
    w.show()
  }
  if (starting) w.call("game.start", files.game.start, {})
  if (from) goOn(w, kept)
  else w.begin()
  flushDevices()
  // Cache the layout fingerprint before the first snapshot.
  if (person) filled()
  return w
}
/** Tells the engine about a world that did not just begin. */
function goOn(w: World, kept: Kept | null): void {
  const { s } = w
  keepCamera(w)
  s.camera.jumps = true
  // What the files of the game have no more is over.
  const { cutscenes, dialogues } = w.files
  if (s.cutscene && !cutscenes.has(s.cutscene.name)) s.cutscene = null
  if (s.talk && !(s.talk.step in (dialogues.get(s.talk.name)?.steps ?? {}) && w.person(s.talk.with))) s.talk = null
  w.resettle(kept !== null)
  if (!kept) host.stand(s.player.at)
  for (const t of s.things) {
    if (t.falls && w.kindOf(t).body === "loose" && !t.gone && !t.holder) host.push(t.slot, t.falls)
    delete t.falls
  }
  w.afoot()
  if (!kept) lampsOff(w)
  w.tellEffects(true)
  s.things.forEach(t => {
    for (const [model, copies] of Object.entries(t.copies)) {
      host.copies(t.slot, model, copies.bytes)
      const [last, before] = t.showed[model]!
      if (last === s.tick && before === last - 1) w.flowing.push({ thing: t, model })
    }
  })
  if (s.look) host.look(s.look)
  host.music(s.music?.name ?? null, s.music?.loud ?? 1, SOFT)
  if (!kept) { seatAll(w); return }
  w.heard = kept.heard as World["heard"]
  if (kept.filling === filled() && kept.heldShapes) {
    for (const [name, xyz] of Object.entries(kept.heldShapes)) {
      const t = w.thing(name)
      if (t?.cloth && !t.holder && !t.gone) host.resumeShape(t.slot, xyz)
    }
  }
  host.standAs(s.player.at, s.player.velocity, s.player.grounded, !!s.player.swims, true)
  seatAll(w)
  if (!isExact(kept, filled()) || !host.bringMotion(kept.motion)) for (const [name, { speed, spin }] of Object.entries(kept.speeds)) { const t = w.thing(name); if (t && !t.holder && !t.gone) host.moveAs(w.number(t), speed, spin) }
}
/** Works something out when it is asked for, and not again. */
function once<T extends string>(f: () => T): () => T { let made: T | null = null; return () => (made ??= f()) }
/** A short text that is another one for another content. */
function mark(text: string): string {
  let a = 0x811c9dc5, b = 0x9e3779b9
  for (let i = 0; i < text.length; i++) { const c = text.charCodeAt(i); a = Math.imul(a ^ c, 0x01000193); b = Math.imul(b ^ c, 0x85ebca6b) ^ (b >>> 13) }
  return (a >>> 0).toString(16).padStart(8, "0") + (b >>> 0).toString(16).padStart(8, "0")
}
/** The place that is open as it is at its beginning, with its things where they were put. */
function fresh(seed: number): WorldState {
  const { files } = game()
  const f = filling!
  const def: PlaceDef = files.places.get(laid!.name)!
  const brought = new Map((arrival?.items ?? []).filter(i => f.things.some(t => t.name === i.name)).map(i => [i.name, i]))
  const copy = (d: Record<string, Data> | undefined): Record<string, Data> => cloned(d ?? {})
  const person = (name: string, kind: string, at: [number, number, number], heading: number, state: Record<string, Data>, route: string[], wait: number): WorldState["people"][number] => ({
    name, kind, state, at: [...at], heading, speed: 0, side: 0, spin: 0, sneaks: false, posture: "stands", seat: null, act: null, stance: null, items: [], task: resting(0), route: { spots: route, wait }, notice: 0, sees: {}, saying: null, looks: null, stride: 0, loops: [], clothes: clothesOf(files, kind), slot: -1, spawned: false, until: null, aim: null, pushed: [0, 0, 0],
  })
  const came = arrival?.at ? laid!.map.at(arrival.at) : null
  const start = { at: came ?? laid!.start.at, heading: laid!.start.heading }
  const s: WorldState = {
    place: laid!.name, time: 0, tick: 0, dt: 1 / 60, dice: seed | 0, stage: "play", ending: "", shared: { ...copy(files.game.state), ...copy(arrival?.shared) },
    things: f.things.filter(t => !t.spare).map((t, slot) => ({
      name: t.name, kind: t.kind, state: { ...copy(files.kinds.get(t.kind)!.state), ...copy(brought.get(t.name)?.state ?? def.things[t.name]!.where["state"]) }, home: { at: [...t.at], turn: [...t.turn] }, placed: [...t.at],
      at: [...t.at], turn: [...t.turn], pose: freshPose(), shown: true, gone: false, holder: brought.has(t.name) ? "player" : null, model: t.model, lit: true, effect: null, track: null, held: 0, copies: {}, showed: {}, slot, spawned: false, until: null, flight: null, stuck: null, ...freshCloth(files.kinds.get(t.kind)!, files.garments),
    })),
    people: f.people.filter(p => !p.spare).map((p, slot) => {
      const where = def.things[p.name]!.where
      return { ...person(p.name, p.kind, p.at, p.heading, { ...copy(files.characters.get(p.kind)!.state), ...copy(where["state"]) }, (where["patrol"] as string[] | undefined) ?? [], (where["wait"] as number | undefined) ?? 2), slot }
    }),
    player: { ...person("player", "player", start.at, start.heading, {}, [], 0), items: [...brought.keys()], pitch: 0, velocity: [0, 0, 0], grounded: true, runs: false, height: builtAs(files, filling!.player).eyes, lit: 1, target: null, hint: null, recoil: 0, settles: 0 },
    turns: {}, named: {}, removed: [], keys: {}, pad: { ...NO_PAD, pulls: {} }, timers: [], effects: [], effects_made: 0, grips: [], grips_made: 0, touching: [], inside: {}, screens: { ...NO_SCREENS }, look: null, loops: [], music: def.music ? { name: def.music, loud: 1 } : null, next: null, arrival,
    camera: freshCamera(), pointer: null, going: null, cutscene: null, talk: null,
  }
  host.reset()
  f.things.forEach((t, i) => {
    if (t.spare) return
    host.put(i, t.at, t.turn, true)
    host.model(i, t.model)
    host.body(i, brought.has(t.name) ? 0 : t.body === "still" ? 1 : t.body === "loose" ? 2 : 3)
  })
  host.stand(s.player.at)
  if (def.look) host.look(typeof def.look === "string" ? { from: def.look } : def.look)
  host.music(def.music ?? null, 1, SOFT)
  return s
}

/** Whether something or someone is there that can hold a cloth. */
const holds = (s: WorldState, who: string): boolean => who === "player" || [...s.things, ...s.people].some(x => x.name === who)
/** Transfer simulation state after a script reload or a snapshot restore. */
function carryOver(from: WorldState, to: WorldState, kept: Kept | null = null): void {
  if (from.place !== to.place) return
  const { files } = game()
  const same = (a: unknown, b: unknown): boolean => JSON.stringify(a) === JSON.stringify(b)
  const keepState = (was: Record<string, Data>, now: Record<string, Data>): void => { for (const k of Object.keys(now)) if (k in was && fits(was[k], now[k]) && (typeof was[k] === typeof now[k] || now[k] === null || was[k] === null)) now[k] = was[k]! }
  Object.assign(to, { turns: from.turns ?? {}, named: from.named ?? {}, time: from.time, tick: from.tick, dt: from.dt, dice: from.dice, stage: from.stage, ending: from.ending, touching: from.touching, inside: from.inside, pad: { ...to.pad, ...from.pad }, screens: from.screens.modal ? { ...NO_SCREENS } : { ...from.screens }, look: from.look ?? null, camera: from.camera ?? to.camera, going: from.going ?? null, cutscene: from.cutscene ?? null, talk: from.talk ?? null })
  if (kept && from.next && from.next.snapshot === undefined && files.places.has(from.next.place)) to.next = from.next
  keepState(from.shared, to.shared)
  const exact = kept !== null && isExact(kept, filled())
  // All goes on as it was, beside the numbers of the engine and what the files tell.
  to.things = to.things.map(t => {
    const was = from.things.find(x => x.name === t.name && x.kind === t.kind)
    if (!was) return t
    keepState(was.state, t.state)
    const { state, slot, placed, model } = t
    if (t.cloth && was.cloth?.adjusted) {
      const known = t.cloth.closed
      t.cloth.adjusted = Object.fromEntries(Object.entries(was.cloth.adjusted).filter(([name]) => Object.hasOwn(known, name)))
    }
    // What moved since the place put it stays there, unless the place puts it elsewhere now.
    const stays = exact || (kept ? kept.moved.includes(t.name) : !was.track && same(was.placed, placed))
    return { ...t, ...was, state, slot, placed, cloth: t.cloth, home: stays ? was.home : t.home, ...(exact ? {} : { model, lit: true, shown: true }) }
  })
  const removed = new Map((from.removed ?? []).map(p => [p.name, p])), spots = laid!.map.spots()
  const people = to.people.map(p => {
    const was = [...from.people, ...removed.values()].find(x => x.name === p.name && x.kind === p.kind)
    if (!was) return p
    keepState(was.state, p.state)
    const { state, slot } = p
    return { ...p, ...was, state, slot, route: was.route.told && was.route.spots.every(x => spots.includes(x)) ? was.route : p.route }
  })
  to.people = people.filter(p => !removed.has(p.name))
  to.removed = people.filter(p => removed.has(p.name))
  carrySpawned(files, spares, from, to, keepState, exact)
  for (const t of to.things) if (t.holder && t.holder !== "player" && !to.people.some(p => p.name === t.holder)) t.holder = null
  to.effects = (from.effects ?? []).filter(e => e.thing === null || to.things.some(t => t.name === e.thing))
  to.effects_made = from.effects_made ?? 0
  to.grips = (from.grips ?? []).filter(g => stillHeld(files, to.things, g) && [g.cloth, g.of].every(n => n === null || to.things.some(t => t.name === n && t.cloth)) && (!g.by || typeof g.by !== "object" || !("who" in g.by) || holds(to, g.by.who))).map(g => ({ ...g, holds: g.holds ?? true, off: g.off ?? null }))
  to.grips_made = from.grips_made ?? 0
  to.loops = (from.loops ?? []).filter(l => files.sounds.has(l.name) && (l.who === null || [...to.things, ...to.people].some(x => x.name === l.who)))
  if (from.music === null || (from.music && files.recordings.has(from.music.name))) to.music = from.music
  to.player = { ...to.player, ...from.player }
  for (const p of [to.player, ...to.people]) p.items = p.items.filter(n => to.things.some(t => t.name === n && t.holder === p.name))
  host.stand(to.player.at, kept !== null)
  // What is not there in these files any more is nobody's aim, and no event waits for it.
  const there = new Set(["player", ...to.things.map(t => t.name), ...to.people.map(p => p.name)])
  for (const p of [to.player, ...to.people]) { mended(p, there, to.time); p.clothes = keptClothes(files, p, ready[p.kind], to.things) }
  const has = (name: string, t: string): boolean => { const p = [to.player, ...to.people].find(p => p.name === name); return !!p && (p.items.includes(t) || !!p.clothes?.worn.some(x => x.thing === t)) }
  for (const t of to.things) if (t.cloth && t.holder && !has(t.holder, t.name)) t.holder = null
  const events = new Map([...to.things, ...to.people].map(x => [x.name, Object.keys((files.kinds.get(x.kind) ?? files.characters.get(x.kind))?.events ?? {})]))
  to.timers = from.timers.filter(t => events.get(t.who)?.includes(t.event))
}

/** What code gave back, as data that can be printed: things by their names. */
function plain(x: unknown, depth = 0): unknown {
  if (x === undefined) return null
  if (x === null || typeof x !== "object") return typeof x === "number" ? Math.round(x * 1000) / 1000 : typeof x === "function" ? "a function" : x
  if (depth > 6) return "..."
  if (Array.isArray(x)) return x.slice(0, 200).map(y => plain(y, depth + 1))
  if (Object.getPrototypeOf(x) !== Object.prototype) return inWords(x)
  return Object.fromEntries(Object.entries(x).slice(0, 100).map(([k, v]) => [k, plain(v, depth + 1)]))
}

/** Puts the player in front of someone, or at the side of them that is free. */
function putBefore(w: World, who: PersonState): void {
  let refused: unknown
  for (const [side, far] of [0, 40, -40, 80, -80, 130, -130, 180].flatMap(a => [1.2, 0.8].map(d => [a, d] as const))) {
    try { return w.playerFace.put({ at: add(who.at, scale(ahead(who.heading + side * RADIANS), far)) }) } catch (e) { refused ??= e }
  }
  throw refused
}

/** Hands the screens to the engine when they changed, and tells what the engine has to do beside showing the world. */
function shown(w: World, turned: boolean): object | undefined {
  const now = screens!.isFree(w)
  const other = now !== free
  if (other) host.mouse(now)
  free = now
  if (other || free || screens!.changed) host.paint(screens!.picture(free))
  const problems = takeProblems(w)
  if (!w.s.next && !problems.length && !turned) return undefined
  return { next: w.s.next?.place ?? null, problems, turn: turned ? [w.s.player.heading, w.s.player.pitch] : null }
}

/** What ended the last call, for `engine_trace`. */
let ended: Told | null = null

for (const [name, f] of Object.entries(calls)) {
  (globalThis as unknown as Record<string, unknown>)[name] = (text: string): string => {
    let out: unknown
    try { out = f(text) } catch (e) { ended = told(e); throw e }
    return out === undefined ? "" : JSON.stringify(out)
  }
}
