/** The functions that a game's files call. Each returns what it was given with a mark, and world.ts does the rest. */
import type { Scene } from "./areas.js"
import type { Travel } from "./carriers.js"
import { Refusal } from "./refusal.js"
import type { CameraDef } from "./camera.js"
import { isCloth } from "./cloth.js"
import type { ClothDef } from "./cloth.js"
import type { PoseEffect } from "./effects.js"
import type { LandFacts } from "./land.js"
import type { RenderData } from "ichor"
import type { V3 } from "./host.js"
import type { ThingFacts } from "./facts.js"
import type { Recording } from "./recordings.js"
import type { AnimalBody } from "./animals.js"
import type { ClipFacts } from "./stances.js"
import type { PersonBody } from "./figures.js"
import type { GarmentFacts } from "./clothes.js"
import type { Drives } from "./vehicles.js"
import type { Aim } from "./shots.js"
import type { Worn, WornPlace } from "./worn.js"

/* eslint-disable @typescript-eslint/no-explicit-any */
export type Data = string | number | boolean | null | Data[] | { [key: string]: Data }
export type Rule = (event: any) => void
export interface Pose extends RenderData { parent?: string | null; local?: V3; rotation?: V3; roll?: number; pivot?: V3; scale?: number | V3; turn?: number; tilt?: number; slide?: V3; seconds?: number; shown?: boolean; model?: string; lit?: boolean; effect?: string | PoseEffect | null; play?: number; fabric?: string; color?: string; fastened?: Record<string, number | boolean> }

export interface KindDef extends ThingFacts {
  model: string | { box: V3; color?: string } | ClothDef
  label?: string | ((event: any) => string)
  state?: Record<string, Data>
  body?: "still" | "loose" | "thin" | "flying"
  most?: number
  names?: readonly string[]
  forms?: readonly string[]
  shows?: readonly string[]
  aim?: Aim
  target?: boolean
  carry?: boolean
  worn?: WornPlace | Worn
  hint?: (event: any) => string | null
  pose?: (event: any) => Pose
  travel?: (event: any) => Travel
  drives?: boolean | Partial<Drives>
  climb?: boolean | "ladder" | "rope"
  on?: Record<string, Rule>
  events?: Record<string, Rule>
}
/** A garment by its name, or with what is different about it on this person. */
export type WearDef = string | { garment: string; dye?: string; tucked?: boolean; fastened?: Readonly<Record<string, number | boolean>>; thing?: string; as_it_is?: boolean }
/** Clothes that go together, and all that someone comes to have on. `any` stands for each choice of some of its garments. */
export type OutfitDef = readonly (string | { garment: string; tucked?: boolean } | { kind: string })[]
export type WardrobeDef = readonly (OutfitDef | { any: OutfitDef })[]
export interface CharacterDef {
  figure: string
  wear?: readonly WearDef[]
  wardrobe?: WardrobeDef
  most?: number
  names?: readonly string[]
  label?: string | ((event: any) => string)
  state?: Record<string, Data>
  walk?: number
  run?: number
  sneak?: number
  sight?: { far?: number; wide?: number } | false
  hearing?: number
  notices?: string[]
  hint?: (event: any) => string | null
  on?: Record<string, Rule>
  events?: Record<string, Rule>
}
export type ViewName = "eyes" | "behind" | "above" | "angle" | "side" | "fixed"
export interface PlayerDef { view?: ViewName; label?: string; pointer?: boolean; click_to_walk?: boolean; camera_far?: number; camera_turn?: number; camera_down?: number; camera_fov?: number; camera_cut?: number | false; camera_back?: number; camera_right?: number; camera_up?: number; figure?: string; wear?: readonly WearDef[]; wardrobe?: WardrobeDef; walk?: number; run?: number; sneak?: number; reach?: number; throws?: number; pulls_up?: number }
export interface GameDef {
  rendering?: import("ichor").Rendering
  light?: import("ichor").GameDef<{}>["light"]
  title: string
  first: string
  state?: Record<string, Data>
  display?: () => import("ichor").Display
  start?: Rule
  network?: Rule
  back?: Rule
  theme?: import("ichor").GameDef<{}>["theme"]
  uiScale?: (width: number, height: number) => number
  player?: PlayerDef
  keys?: Record<string, string | readonly string[]>
  effects?: boolean
}
export interface Put { put: string; where: Record<string, any> }
export interface PlaceDef {
  base?: string
  land?: LandFacts
  look?: string | object
  music?: string
  areas?: Record<string, any>
  things: Record<string, Put>
  start: string | { at: string | V3; facing?: string | number }
  goal?: (event: any) => boolean
  on?: Record<string, Rule>
  view?: ViewName
  /** Fixed cameras, by the areas that they show. */
  cameras?: Record<string, CameraDef>
}
type Line = readonly [who: string | null, text: string]
export interface ShotDef { camera: CameraDef; to?: CameraDef; blend?: number; seconds?: number; says?: Line | readonly Line[]; do?: Rule; until?: (event: any) => boolean; within?: number }
export interface CutsceneDef { place: string; shots: ShotDef[]; end?: Rule; back?: number; bars?: boolean }
export interface ChoiceDef { text: string; if?: (event: any) => boolean; do?: Rule; next?: string }
export interface StepDef { says: string | Line | readonly Line[]; do?: Rule; choices?: ChoiceDef[]; next?: string | ((event: any) => string | null) }
export interface DialogueDef { with: string; start?: string; steps: Record<string, StepDef>; end?: Rule; camera?: "cuts" | "stays" }
/** What a game says about a material of a model file, by its name there. */
export type FileMaterials = Readonly<Record<string, { readonly is?: string; readonly like?: string; readonly fabric?: string; readonly threads?: string; readonly bolt?: readonly number[]; readonly thin?: boolean; readonly pictures?: Readonly<Record<string, string>>; readonly normal?: string; readonly alpha?: string; readonly bright?: number; readonly vertex_colors?: boolean }>>
export interface ModelDef extends ThingFacts { size: V3; file?: string; origin?: "middle" | "file"; turn?: number; materials?: FileMaterials; hidden?: readonly string[]; clips?: readonly string[]; words?: string; parts?: object[]; vessel?: boolean; body?: "thin"; drives?: Drives; climb?: "ladder" | "rope"; hinge?: "middle" | "left" | "right"; top?: number; credit?: string; placeholder?: boolean }
/** The name of a material, or what it is made of. */
export interface MaterialDef { of?: string; color?: string; rough?: number; metal?: boolean; fabric?: string; thin?: boolean; glow?: number; beam?: number; grain?: boolean; grip?: number; pictures?: string; wide?: number; like?: string; credit?: string; words?: string }
export interface ScreenDef { show?: (event: any) => boolean; viewKey?: (event: any) => readonly (string | number | boolean | null)[] | null; view: (event: any) => any; back?: Rule; modal?: boolean; open?: Rule; close?: Rule; page?: Rule; pauses?: boolean; layer?: number; cutscenes?: boolean; shows?: readonly EngineLine[] }
/** What the engine shows of a game by itself. */
export type EngineLine = "prompt" | "message" | "lines"
/** What a file in texts/ has. `main` is the one that says which texts there are. */
export interface TextsDef { main: boolean; all: Record<string, string | ((...given: never[]) => string)> }
export interface TestDef { place: string; within?: number; timeout?: number; play(event: any): void; always?: (event: any) => boolean }

export type Made =
  | { of: "game"; def: GameDef } | { of: "kind"; def: KindDef } | { of: "character"; def: CharacterDef } | { of: "place"; def: PlaceDef }
  | { of: "model"; def: ModelDef } | { of: "material"; def: MaterialDef } | { of: "screen"; def: ScreenDef } | { of: "test"; def: TestDef } | { of: "texts"; def: TextsDef }
  | { of: "cutscene"; def: CutsceneDef } | { of: "dialogue"; def: DialogueDef } | { of: "base"; def: Scene }

export { mesh, copies } from "./geometry.js"
export const rendering = (def: import("ichor").Rendering) => def
export const game = (def: GameDef): Made => ({ of: "game", def })
/** What is worn can be taken, too, and a cloth is in nobody's way. */
export const kind = (def: KindDef): Made => ({ of: "kind", def: isCloth(def.model) ? { body: "thin", ...def } : def.worn && !def.carry ? { ...def, carry: true } : def })
export const character = (def: CharacterDef): Made => ({ of: "character", def })
export const place = (def: PlaceDef): Made => ({ of: "place", def })
export const model = (def: ModelDef): Made => ({ of: "model", def })
export const material = (def: MaterialDef): Made => ({ of: "material", def })
export const base = (def: Scene): Made => ({ of: "base", def: { ...def, own: true } })
export const each = <T>(of: number | readonly T[], part: (item: T | number, i: number) => object | readonly object[]): object =>
  ({ parts: (typeof of === "number" ? Array.from({ length: of }, (_, i) => i) : of).flatMap((x: T | number, i) => part(x, i)) })
export { motion, stagger } from "./ui.js"
export { audio, graphics, input, ui } from "./devices.js"
export { storage } from "./storage.js"
export { multiplayer } from "./multiplayer.js"
export { bitReader, bitWriter } from "./bits.js"
export { thumbnails } from "./thumbnails.js"
export const screen = (def: ScreenDef): Made => ({ of: "screen", def })
export const test = (def: TestDef): Made => ({ of: "test", def })
export const cutscene = (def: CutsceneDef): Made => ({ of: "cutscene", def })
export const dialogue = (def: DialogueDef): Made => ({ of: "dialogue", def })
export const texts = (all: TextsDef["all"]): Made => ({ of: "texts", def: { main: true, all } })
export const translation = (all: TextsDef["all"]): Made => ({ of: "texts", def: { main: false, all } })
export const put = (name: string, where: Record<string, any>): Put => ({ put: name, where })
export const room = (size: string, how: object): object => ({ room: size, ...how })
/** A zone full of water, with walls around it that stand on the ground. */
export const pool = (from: number[], to: number[], how: { deep?: number; walls?: string | null; spots?: object } = {}): object => ({ zone: true, from, to, spots: how.spots ?? {}, water: { deep: how.deep ?? 1.4, walls: how.walls === undefined ? "tiles" : how.walls } })
export const zone = (from: number[], to: number[], spots?: object): object => ({ zone: true, from, to, spots: spots ?? {} })

/** All files of a game by what they are, with the name that their file gives them. */
export interface Files {
  game: GameDef
  kinds: Map<string, KindDef>
  /** Those of `kinds` that have no file, because a place puts their model by its name. */
  plain: Set<string>
  characters: Map<string, CharacterDef>
  places: Map<string, PlaceDef>
  models: Map<string, ModelDef>
  /** The names of the clips in the files of these models. */
  clips_there: Map<string, readonly string[]>
  /** Where the middle of the bottom of a model is from the origin of its file, for those with `origin: "file"`. */
  origins: Map<string, V3>
  materials: Map<string, MaterialDef>
  /** Its own scenes to build places on. */
  bases: Map<string, Scene>
  screens: Map<string, ScreenDef>
  tests: Map<string, TestDef>
  cutscenes: Map<string, CutsceneDef>
  dialogues: Map<string, DialogueDef>
  /** Decibels a meter away of all sounds that the game can make, and those of them that are files in assets/. */
  sounds: Map<string, number>
  recordings: Map<string, Recording>
  /** The movements in assets/clips. */
  clips: Map<string, ClipFacts>
  /** Those of the figures that are people. */
  people?: Record<string, PersonBody>
  /** The figures that are animals. */
  animals?: Record<string, AnimalBody>
  /** What there is to wear, and the figures that garments fit. */
  garments: Record<string, GarmentFacts>
  bodies: readonly string[]
  /** By the short names of their languages. */
  texts: Map<string, TextsDef>
}

/** What the files of each folder have to export. */
const FOLDERS: Record<string, { is: readonly Made["of"][]; example: string }> = {
  kinds: { is: ["kind", "character"], example: 'export default kind({ model: "chair" })' },
  places: { is: ["place"], example: 'export default place({ things: {}, start: "ground.middle" })' },
  assets: { is: ["model", "material", "base"], example: "export default model({ size: [1, 1, 1], parts: [{ box: [1, 1, 1] }] })" },
  ui: { is: ["screen"], example: "export default screen({ view: () => <text>Hello</text> })" },
  tests: { is: ["test"], example: 'export default test({ place: "home", play({ bot }) { bot.wait(1) } })' },
  cutscenes: { is: ["cutscene"], example: 'export default cutscene({ place: "home", shots: [{ camera: { look: "player", size: "body" }, seconds: 3 }] })' },
  dialogues: { is: ["dialogue"], example: 'export default dialogue({ with: "anna", steps: { hello: { says: "Good evening." } } })' },
  texts: { is: ["texts"], example: 'export default texts({ begin: "Begin" })' },
}

/** Seconds that a test can have the computer for at most. */
const LONGEST_TIMEOUT = 120

/** Sorts the default exports of all files. `made` has them by path, without the ending. */
export function sorted(made: Record<string, unknown>): { files: Files; problems: Refusal[] } {
  const files: Files = { game: { title: "", first: "" }, garments: {}, bodies: [], kinds: new Map(), plain: new Set(), characters: new Map(), places: new Map(), models: new Map(), clips_there: new Map(), origins: new Map(), materials: new Map(), bases: new Map(), screens: new Map(), tests: new Map(), clips: new Map(), texts: new Map(), sounds: new Map(), recordings: new Map(), cutscenes: new Map(), dialogues: new Map() }
  const problems: Refusal[] = []
  for (const [path, value] of Object.entries(made)) {
    const [folder, name] = path.includes("/") ? [path.slice(0, path.indexOf("/")), path.slice(path.lastIndexOf("/") + 1)] : ["", path]
    const m = value as Made | undefined
    const has = m && typeof m === "object" && "of" in m ? m.of : null
    if (path === "game") {
      if (has === "game") files.game = (m as { def: GameDef }).def
      else problems.push(new Refusal("game.ts has to export a game", { at: "game.ts", example: 'export default game({ title: "Home", first: "home" })' }))
      continue
    }
    const want = FOLDERS[folder]
    // Files in other folders, and those without a default export, are helpers that others import.
    if (!want || value === undefined) continue
    if (!has || !want.is.includes(has)) {
      problems.push(new Refusal(`a file in ${folder}/ has to export a ${want.is.join(" or a ")}`, { at: path, example: want.example }))
      continue
    }
    if (m!.of === "kind") files.kinds.set(name, m!.def)
    else if (m!.of === "character") files.characters.set(name, m!.def)
    else if (m!.of === "place") files.places.set(name, m!.def)
    else if (m!.of === "model") files.models.set(name, m!.def)
    else if (m!.of === "material") files.materials.set(name, m!.def)
    else if (m!.of === "base") files.bases.set(name, m!.def)
    else if (m!.of === "screen") files.screens.set(name, m!.def)
    else if (m!.of === "test") {
      files.tests.set(name, m!.def)
      const { timeout = 1 } = m!.def
      if (!(timeout > 0 && timeout <= LONGEST_TIMEOUT)) problems.push(new Refusal(`a test can have a timeout of up to ${LONGEST_TIMEOUT} seconds, and not ${timeout}`, { at: path, example: "timeout: 60" }))
    }
    else if (m!.of === "cutscene") files.cutscenes.set(name, m!.def)
    else if (m!.of === "dialogue") files.dialogues.set(name, m!.def)
    else if (m!.of === "texts") files.texts.set(name, m!.def)
  }
  return { files, problems }
}
