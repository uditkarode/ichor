/**
 * The world while it runs: things, characters and the player, their state, and the rules that change it.
 *
 * All that lasts is in `WorldState`, which is plain data. The rest can be made from it and the files of the game.
 */
import { beginCamera, cameraFace, direct, hasOrbitInput, isBodiless, looksOn, pace as paceOf, setPace, turnFrom } from "./camera.js"
import type { CameraState, Pose as CameraPose } from "./camera.js"
import { aimAround, needsBody, pan, point, send as sendPlayer, steer } from "./control.js"
import type { Going, PointerState } from "./control.js"
import { clothAt, fastenedIn, grip, gripsOf, lay, posed, release, seeCloths, showCloth, tellGrips } from "./cloth.js"
import type { ClothPart, ClothState, GripDef, GripState } from "./cloth.js"
import { Costs, lineOf } from "./cost.js"
import { filmed, play as playCutscene, roll } from "./cutscene.js"
import type { CutsceneState, Unframed } from "./cutscene.js"
import { dialogueFace, goOn as nextLine, listens, overheard, speaks, talk } from "./dialogue.js"
import type { TalkState } from "./dialogue.js"
import type { CharacterDef, Data, EngineLine, Files, KindDef, ModelDef, PlaceDef, PlayerDef, Pose, Rule, WearDef } from "./defs.js"
import { showModel } from "./handover.js"
import { isOver, MOST_EFFECTS, newEffect } from "./effects.js"
import type { EffectLook, EffectState, PoseEffect } from "./effects.js"
import { DOING, host } from "./host.js"
import type { Q4, V3 } from "./host.js"
import { eyesIn, wade, wet } from "./swimming.js"
import type { SwimState } from "./swimming.js"
import { giveWay, goOn, resume, ridersOf, takeAlong, trackOf } from "./carriers.js"
import type { TrackState, Travel } from "./carriers.js"
import { Copies, Held, NO_COPIES, State } from "./kernels.js"
import { attributes, deformation, dynamicPart, rotation, scaleOf } from "./geometry.js"
import { cameraValues } from "./rendering.js"
import type { CameraFrame, Vec3 } from "ichor"
import { spotsOf } from "./level.js"
import type { Level } from "./map.js"
import { actOf, bodyOf, eyesOf, noHands } from "./animals.js"
import { handle, handOn, layDown, middleOf, pointOf, startAct, touches, WHOLE } from "./moves.js"
import type { ActState } from "./moves.js"
import type { PadInput, PadState } from "./pads.js"
import { moveOn, resting } from "./people.js"
import type { TaskState } from "./people.js"
import { keptIn, snapshot } from "./snapshot.js"
import type { Kept } from "./snapshot.js"
import { needHold, needSeat, told as factOf } from "./facts.js"
import { input, ui } from "./devices.js"
import { Story, short } from "./story.js"
import { noNumber, notNumber, Refusal, unknown } from "./refusal.js"
import { CLEAR, COVERS, FAINT } from "./sounds.js"
import { aim, around, blast, fly, FAR, hitFor, isOnTarget, launch, reload, reloads, shoot, showAims, slide, stick, trace, traceTo } from "./shots.js"
import type { AimState, Flight, Shot, Stuck } from "./shots.js"
import { bring, expire, itemsOf, removePerson, removeThing, spawn } from "./spawn.js"
import type { Spares, SpawnDef } from "./spawn.js"
import { ANYBODY, builtAs, EYES_LOW, EYES_LYING, EYES_SITTING } from "./figures.js"
import { gestureNames, isGesture, isStance, mostOf, secondsOf, showStance, STANCES, stanceNames } from "./stances.js"
import type { StanceState } from "./stances.js"
import { canWear, clothTrack, moveCloth, needWithout, piecesOff, putOn } from "./clothes.js"
import type { Clothes, ClothCue, Wardrobe } from "./clothes.js"
import type { Held as UiHeld } from "./ui.js"
import { layoutSize } from "./ui.js"
import { drive, driverOf, getIn, getOut, isVehicle, lampsOff, isLost, ride, ridersIn, seatedEyes, seatLeft, speedOf, vehicleOf, driveTask } from "./vehicles.js"
import type { RideState } from "./vehicles.js"
import { catchOn, climb, climbOnto, pullUpHere } from "./climbing.js"
import { inHands } from "./worn.js"
import type { ClimbState } from "./climbing.js"
import { headingTo, wrapped, add, ahead, byHeading, clamp, degrees, distance, dot, flat, headingOf, RADIANS, scale, sub, times, turned, unit } from "./vec.js"

/** How `put` gets something to its place. */
interface Put { moves?: boolean }

export interface ThingState {
  name: string
  kind: string
  state: Record<string, Data>
  /** Where the place put it, or where it was put since. Its pose is beside this. */
  home: { at: V3; turn: Q4 }
  /** Where the place put it. */
  placed: V3
  at: V3
  turn: Q4
  parent?: string | null
  basis?: Basis
  appearance?: number[]
  /** turn, tilt, slide, roll, scale and pivot: as they are, where they began, where they go to, and when. */
  pose: { now: number[]; from: number[]; to: number[]; begun: number; seconds: number }
  shown: boolean
  gone: boolean
  holder: string | null
  model: string
  /** Whether what glows on it does. */
  lit: boolean
  /** Seconds that the clips of its model played. */
  played?: number
  /** Copies of models that it shows, by the name of the model. */
  copies: Record<string, Copies>
  /** The last two ticks in which it showed copies of a model. */
  showed: Record<string, readonly [last: number, before: number]>
  /** Its number in the engine. */
  slot: number
  /** Whether a rule brought it in, and the second at which it goes by itself. */
  spawned: boolean
  until: number | null
  /** How it flies, and what it sticks to, for what is made to fly. */
  flight: Flight | null
  stuck: Stuck | null
  /** How fast it was when the state was saved, for loose things. */
  falls?: V3
  /** Where it is on the way that the place gave it, and until when it stands still because someone was in its way. */
  track: TrackState | null
  held: number
  /** The effect that its pose asks for, as text, and the number of that among `effects`. */
  effect: { as: string; id: number } | null
  /** For what drives: whether its motor or its tires are heard, and whether the pose of its kind says when its lamps are on. */
  runs?: boolean
  own_light?: boolean
  /** For a cloth. */
  cloth?: ClothState | undefined
}
export interface PersonState {
  name: string
  kind: string
  state: Record<string, Data>
  at: V3
  heading: number
  /** Meters a second along the heading and to the right of it, and radians a second that they turn. */
  speed: number
  side: number
  spin: number
  sneaks: boolean
  posture: "stands" | "sits" | "lies"
  /** What they sit on. */
  seat: string | null
  /** What they do with their hands or their whole body right now. */
  act: ActState | null
  /** How they carry their body until a rule tells otherwise. */
  stance: StanceState | null
  items: string[]
  task: TaskState
  /** Where they patrol, and whether a rule told that. */
  route: { spots: string[]; wait: number; told?: boolean }
  /** How far they made out the player. */
  notice: number
  /** What they have in sight, or had a moment ago: where it was, and for how long it is gone. */
  sees: Record<string, { last: V3; gone: number }>
  saying: { text: string; until: number } | null
  looks: V3 | null
  /** Meters walked since the last foot came down. */
  stride: number
  /** The sounds that go on and that they know of, by `keyOf`. */
  loops: string[]
  /** Their number in the engine, whether a rule brought them in, and the second at which they go by themselves. */
  slot: number
  spawned: boolean
  until: number | null
  aim: AimState | null
  /** What they wear that is made of cloth. */
  clothes?: Clothes
  /** Since when they fill what they aim with, and for how long. */
  reload?: { begun: number; seconds: number } | null
  /** How fast they slide after a push. */
  pushed: V3
  /** What they ride in, and until when nothing that drives hits them again. */
  rides?: RideState | null
  /** What they climb, and until when they get on nothing after that. */
  climbs?: ClimbState | null
  /** How they swim, while the water is deep where they are. */
  swims?: SwimState | null
  free?: number
  struck?: number
}
/** A sound that goes on: of a thing or a character, or at a point. */
export interface Loop { name: string; who: string | null; at: V3; loud: number; only_player: boolean; speech: boolean; pitch?: number }
export const keyOf = (l: Loop): string => `${l.name}:${l.who ?? l.at.join(",")}`
export interface PlayerState extends PersonState {
  pitch: number
  velocity: V3
  grounded: boolean
  runs: boolean
  height: number
  lit: number
  target: string | null
  hint: { text: string; until: number } | null
  /** Radians that a shot still turns the view up by, and those that it comes back by after that. */
  recoil: number
  settles: number
}
export interface WorldState {
  captureViews?: Record<string, number[]>
  meshVertices?: Record<string, number[]>
  shaderValues?: Record<string, number>
  place: string
  time: number
  tick: number
  dt: number
  dice: number
  stage: "play" | "won" | "lost"
  ending: string
  shared: Record<string, Data>
  things: ThingState[]
  people: PersonState[]
  player: PlayerState
  timers: { at: number; who: string; event: string }[]
  /** Sparks, fire and the like, and how many there were since the place began. */
  effects: EffectState[]
  effects_made: number
  /** All that holds a cloth, and how many of these there were. */
  grips: GripState[]
  grips_made: number
  /** Who touches whom, and who is in which area, so that rules hear of the beginning. */
  touching: string[]
  inside: Record<string, string>
  /** For each kind that is spawned the spare one that comes next, and how many got a name. */
  turns: Record<string, number>
  named: Record<string, number>
  /** Characters of the place that a rule took away. */
  removed: PersonState[]
  /** The game's own keys that are down, with the second at which each went down. */
  keys: Record<string, number>
  /** What the player does with a gamepad. */
  pad: PadState
  /** Screen focus, pause state and active modal. */
  screens: ScreensState
  /** What a rule changed about the look of the place, all in one. */
  look?: Readonly<Record<string, unknown>> | null
  loops: Loop[]
  /** The sound file that plays as music. */
  music: { name: string; loud: number } | null
  /** A pending place change, restart or snapshot restore. */
  next: { place: string; at?: string; snapshot?: string; /** The place that is open begins again, with what the player came with. */ anew?: boolean } | null
  /** What came along from another place. */
  arrival: Arrival | null
  camera: CameraState
  /** What the mouse is at in a game with a pointer, the way that the player walks by themselves, the cutscene and the dialogue of now. */
  pointer: PointerState | null
  going: Going | null
  cutscene: CutsceneState | null
  talk: TalkState | null
}
export interface ScreensState extends UiHeld {
  paused: boolean
  modal: string | null
}
export const NO_SCREENS: ScreensState = { focus: null, scroll: {}, paused: false, modal: null }
/** The shared state and the things of the player as they were on the way in, and the spot that they come in at. */
export interface Arrival { shared: Record<string, Data>; items: ThingState[]; at: string | null }

/** What the player's hands do in one tick. Angles are in radians. */
export interface Input {
  dt: number
  yaw: number
  pitch: number
  /** From -1 to 1. */
  ahead: number
  side: number
  run: boolean
  sneak: boolean
  jump: boolean
  /** The hand brake of what they drive. */
  brake?: boolean
  use: boolean
  throw: boolean
  /** Names of the game's own keys that went down, and of all that are down. */
  keys: string[]
  down: string[]
  /** The text of a button that is pressed, by a bot. */
  button?: string
  /** Whether `ahead` and `side` go by `yaw` with any camera, as for bots. A player's keys go by a camera that looks on. */
  by_yaw?: boolean
  /** Where the pointer is in the picture, in pixels, whether it is pressed, and how far the wheel turned. */
  pointer?: readonly [number, number]
  click?: boolean
  wheel?: number
  /** Ends a cutscene, or a line of a dialogue. */
  skip?: boolean
  /** A control that a bot gives another value, by its name, and slots that it drags something between. */
  set?: readonly [name: string, value: number | boolean | string]
  drag?: readonly [from: string, to: string]
  /** Whether the escape key went down. */
  escape?: boolean
  /** The gamepad, when it is not at rest, whether the keyboard or the mouse was used, and whether the gamepad turned the view. */
  pad?: PadInput
  keyboard?: boolean
  looked?: boolean
}
export const REST: Input = { dt: 1 / 60, yaw: 0, pitch: 0, ahead: 0, side: 0, run: false, sneak: false, jump: false, use: false, throw: false, keys: [], down: [] }

/** A mistake that a rule made while the world ran. */
export interface Problem { rule: string; error: unknown; count: number }

const HINT_SECONDS = 3.5
/** How long a change of the music takes. */
export const SOFT = 2
export const TOUCH = 0.8
/** Meters around the middle of someone that their feet take. */
const FEET = 0.15
/** How far beside the middle of the view something can be to be used, as a cosine. */
const AIM = Math.cos(24 * RADIANS)
/** Meters a second below which something loose counts as still. */
const STILL = 0.02
const EVERY = { light: 6, sight: 4, target: 3, loops: 20 }
/** Decibels that a sound that goes on has to become quieter before someone who knows of it forgets it. */
const FORGETS = 6
/** Sounds affected by audio.speech. */
const SPOKEN = ["voice", "whisper", "shout"]
/** How deep rules can call rules. */
const DEEPEST = 32

/** Meters of a side of the squares that loose things are sorted into. */
const SQUARE = 2.5
const restPose = () => [0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0]
export const freshPose = (): ThingState["pose"] => ({ now: restPose(), from: restPose(), to: restPose(), begun: 0, seconds: 0 })
const product = (a: V3, b: V3 = [1, 1, 1]): V3 => [a[0] * b[0], a[1] * b[1], a[2] * b[2]]
// The physics body carries the rigid transform. Keep the remaining linear
// transform separately so a rotated child of a scaled parent can shear.
type Basis = [V3, V3, V3]
const identity: Basis = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
const inverseTurn = ([x, y, z, q]: Q4): Q4 => [-x, -y, -z, q]
const cross = ([x, y, z]: V3, [a, b, c]: V3): V3 => [y * c - z * b, z * a - x * c, x * b - y * a]
const linear = (b: Basis | undefined, p: V3) => b ? add(add(scale(b[0], p[0]), scale(b[1], p[1])), scale(b[2], p[2])) : p
const inWorld = (t: ThingState, p: V3) => add(t.at, turned(t.turn, linear(t.basis, p)))
function inLocal(t: ThingState, p: V3): V3 {
  const v = turned(inverseTurn(t.turn), sub(p, t.at))
  if (!t.basis) return v
  const [a, b, c] = t.basis, yz = cross(b, c)
  return scale([dot(v, yz), dot(v, cross(c, a)), dot(v, cross(a, b))], 1 / dot(a, yz))
}

/** The other way around, for what a rule gives as `who` or `by`. */
const STATE = Symbol("state")
function holdsThing(x: unknown, deep: number): boolean {
  return !!x && typeof x === "object" && (STATE in x || (deep > 0 && Array.isArray(x) && x.some(y => holdsThing(y, deep - 1))))
}
/** What things and people have from the engine that a state can have under the same name, for games that count it by themselves. */
const OWN_NAMES = new Set(["speed", "driver", "riders", "vehicle", "climbs", "swims", "dives"])

export class World {
  /** Copies from before a change of the files that a rule showed in each tick. They go when no rule does that any more. */
  flowing: { thing: ThingState; model: string }[] = []
  readonly shaderNames: string[]
  readonly files: Files
  readonly def: PlaceDef
  readonly map: Level
  s: WorldState
  quit = false
  private pending: { text: string; kept: Kept } | null = null
  private deferred: (() => void)[] = []
  bringBack: ((kept: Kept) => void) | null = null
  capture!: (exact: boolean) => Omit<Kept, "state">
  /** Of the tick that runs, for bots and pictures. */
  problems: Problem[] = []
  /** Names of the rules that ran. */
  readonly ran = new Set<string>()
  logs: string[] = []
  readonly story = new Story()
  readonly costs = new Costs()
  /** Pixels of the picture, for what the pointer is at. */
  size: readonly [number, number] = [1920, 1080]
  orbitInput: { right: number; up: number; wheel: number } | null = null
  /** Where the camera of the cutscene or the dialogue is that runs. */
  filming: CameraPose | null = null
  /** What is wrong with the cameras of cutscenes, for `try`. */
  unframed: Unframed[] = []
  /** The cutscenes that began here. */
  readonly played = new Set<string>()
  /** The figure of the player, or null when no camera can show them. */
  figure: string | null = null
  /** What is ready to be worn by each kind of character and by the player. */
  wardrobes: Record<string, Wardrobe> = {}
  /** What the engine heard last about the clothes of each, by the numbers of `host.hold`. */
  private readonly dressed = new Map<number, string>()
  /** Whether the player aims with their eyes, and not with a pointer or by what is near. */
  private eyed = true
  private faces = new Map<string, any>()
  /** What rules get of things and characters, also of those that were just taken away. */
  private shapes = new WeakMap<object, any>()
  private byName = new Map<string, ThingState>()
  private peopleByName = new Map<string, PersonState>()
  /** Things and characters by their numbers in the engine. */
  slots: (ThingState | undefined)[] = []
  roles: (PersonState | undefined)[] = []
  readonly spares: Spares
  uiTime = 0
  /** The screen that runs now, which has to say whether it shows what the engine shows by itself. */
  private screen: string | null = null
  view<T>(screen: string, run: () => T): T {
    this.screen = screen
    try { return run() } finally { this.screen = null }
  }
  private reads(line: EngineLine): void {
    if (this.screen === null || this.files.screens.get(this.screen)!.shows) return
    throw new Refusal(`the screen ${this.screen} reads world.${line} and does not say whether it shows it in place of the engine`, { at: `ui/${this.screen}.tsx`, example: `shows: ["${line}"], or shows: [] while the engine goes on to show it` })
  }
  /** Whether someone aimed in the last tick. */
  aiming = false
  heard: { name: string; at: V3; level: number; by: string | null }[] = []
  private depth = 0
  /** Whether the engine still has to hear of an effect that began or ended. */
  private news = false
  private readonly fresh: () => WorldState
  private readonly body: object = this.makeBodies()
  private readonly thingFace: object = this.makeThings()
  private readonly personFace: object = this.makePeople()
  readonly face: any
  readonly playerFace: any

  /** `fresh` gives the place as it is at its beginning. */
  constructor(files: Files, map: Level, state: WorldState, fresh: () => WorldState, spares: Spares) {
    this.spares = spares
    this.files = files
    this.shaderNames = Object.keys(files.game.rendering?.parameters ?? {})
    this.map = map
    this.s = state
    this.fresh = fresh
    this.def = files.places.get(state.place)!
    this.playerFace = this.makePlayer()
    this.name()
    this.face = this.makeWorld()
  }
  private name(): void {
    this.faces.clear()
    this.byName.clear()
    this.peopleByName.clear()
    this.slots = []
    this.roles = []
    for (const t of this.s.things) this.know(t)
    for (const p of this.s.people) this.know(p)
    for (const p of this.s.removed) this.dress(p)
    this.squared = -1
    this.map.anew()
    for (const x of [...this.s.things, ...this.s.people]) if (x.spawned) this.mapIn(x)
    for (const p of this.s.removed) this.map.leave(p.name)
  }
  private mapIn(x: ThingState | PersonState): void { this.map.enter(x.name, x.kind, x.at, "home" in x ? headingOf(x.turn) : x.heading, "home" in x ? x.slot : -1) }
  private dress(x: ThingState | PersonState): void {
    const face = this.makeFace(x, "home" in x ? this.thingFace : this.personFace)
    this.faces.set(x.name, face)
    this.shapes.set(x, face)
  }
  private know(x: ThingState | PersonState): void {
    this.dress(x)
    if ("home" in x) { this.byName.set(x.name, x); this.slots[x.slot] = x } else {
      this.peopleByName.set(x.name, x)
      this.roles[x.slot] = x
      if (x.spawned) host.named(x.slot, x.name)
    }
  }
  /** Takes someone or something new in. The lists are made anew, for rules spawn while others go through them. */
  enter(x: ThingState | PersonState): void {
    if ("home" in x) this.s.things = [...this.s.things, x]
    else this.s.people = [...this.s.people, x]
    this.know(x)
    this.mapIn(x)
  }
  /** Lets go of someone, or of a thing that was spawned. */
  leave(x: ThingState | PersonState): void {
    if ("home" in x) { this.s.things = this.s.things.filter(t => t !== x); this.slots[x.slot] = undefined; this.byName.delete(x.name) } else {
      this.s.people = this.s.people.filter(p => p !== x)
      this.roles[x.slot] = undefined
      this.peopleByName.delete(x.name)
      if (!x.spawned) this.s.removed.push(x)
    }
    if (x.spawned) this.faces.delete(x.name)
    this.map.leave(x.name)
    for (const p of this.s.people) delete p.sees[x.name]
    // Someone new can get the name.
    delete this.s.inside[x.name]
    this.s.touching = this.s.touching.filter(pair => !pair.split(" ").includes(x.name))
    if (x.spawned) this.s.timers = this.s.timers.filter(t => t.who !== x.name)
    if (this.s.player.target === x.name) this.s.player.target = null
  }
  /** Whether it is in the world, or a thing of the place that can come back. */
  isThere(x: ThingState | PersonState): boolean { return x === this.s.player || ("home" in x ? this.slots[x.slot] === x : this.roles[x.slot] === x) }
  /** What rules get of someone or something. */
  shapeOf(x: ThingState | PersonState): any { return x === this.s.player ? this.playerFace : this.shapes.get(x) }
  stateOf(face: any): ThingState | PersonState { return face[STATE] }
  /** The name of what a rule got, or nothing for anything else. */
  nameOf(x: any): string | null { return x && typeof x === "object" && STATE in x ? x[STATE].name : null }
  /** Those whom a rule names in one of the ways that it can. */
  private one(x: any): ThingState | PersonState | null { return typeof x === "string" ? this.thing(x) ?? this.person(x) : x && typeof x === "object" && STATE in x ? x[STATE] : null }

  // --- Looking things up

  kindOf(t: ThingState): KindDef { return this.files.kinds.get(t.kind)! }
  characterOf(p: PersonState): CharacterDef { return this.files.characters.get(p.kind)! }
  get hands(): Required<Pick<PlayerDef, "walk" | "run" | "sneak" | "reach" | "throws" | "camera_back" | "camera_right" | "camera_up" | "pulls_up">> { return { walk: 1.6, run: 4, sneak: 0.9, reach: 2, throws: 9, camera_back: 2.2, camera_right: 0.75, camera_up: 0.15, pulls_up: 0, ...this.files.game.player } }
  /** Meters back, to the right and up from the player's head to the camera, or null when that is in their eyes. */
  get shoulder(): V3 | null { const h = this.hands; return this.s.camera.view.name === "behind" ? [Math.max(h.camera_back, 0), h.camera_right, h.camera_up] : null }
  modelOf(t: ThingState): ModelDef | null { return this.files.models.get(t.model) ?? null }
  thing(name: string): ThingState | null { return this.byName.get(name) ?? null }
  person(name: string): PersonState | null { return name === "player" ? this.s.player : this.peopleByName.get(name) ?? null }
  headingOfThing(t: ThingState): number { return headingOf(t.turn) }
  number(t: ThingState): number { return t.slot }
  faceOf(name: string): any {
    if (name === "player") return this.playerFace
    const f = this.faces.get(name)
    if (!f) throw unknown("thing", name, [...this.faces.keys()])
    return f
  }
  /** Where something is that a rule names by a thing, a spot, a name or a point. */
  point(where: any): V3 {
    if (Array.isArray(where)) return where as V3
    if (typeof where === "string") {
      const t = this.thing(where) ?? this.person(where)
      if (t) return t.at
      const at = this.map.at(where)
      if (at) return at
      throw unknown("spot or thing", where, [...this.map.spots(), ...this.faces.keys()])
    }
    if (where && typeof where === "object" && STATE in where) return where[STATE].at
    throw new Refusal(`${JSON.stringify(where)} is no place`, { example: 'self.goTo("office.door")' })
  }

  /** Where eyes go to that look at something: the middle of a thing, the face of someone, or a point. */
  middle(what: any): V3 {
    const x = typeof what === "string" ? this.thing(what) ?? this.person(what) : what && typeof what === "object" && STATE in what ? what[STATE] as ThingState | PersonState : null
    if (!x) return this.point(what)
    return "home" in x ? add(x.at, turned(x.turn, [0, this.map.sizeOf(x.model)[1] / 2, 0])) : add(x.at, [0, this.tall(x) - 0.15, 0])
  }
  /** The state of a thing or of someone that a rule names, or null for a spot or a point. */
  meant(what: any): ThingState | PersonState | null { return typeof what === "string" ? this.thing(what) ?? this.person(what) : what && typeof what === "object" && STATE in what ? what[STATE] : null }
  /** Whether a rule turned the player away from where the hands on the mouse had the view. */
  turned(i: Input): boolean { return this.s.player.heading !== i.yaw || Math.abs(this.s.player.pitch - clamp(i.pitch, -1.5, 1.5)) > 1e-9 }

  random(): number {
    let a = (this.s.dice = (this.s.dice + 0x6d2b79f5) | 0)
    a = Math.imul(a ^ (a >>> 15), a | 1)
    a ^= a + Math.imul(a ^ (a >>> 7), a | 61)
    return ((a ^ (a >>> 14)) >>> 0) / 4294967296
  }

  // --- Rules

  /** Runs a rule. What it throws is kept as a problem, so that one mistake does not end the world. */
  call(rule: string, f: ((e: any) => unknown) | undefined, more: object): unknown {
    if (!f) return undefined
    this.ran.add(rule)
    if (this.depth >= DEEPEST) return void this.fail(rule, new Refusal(`rules call each other without an end here`))
    this.depth++
    try { return this.costs.run(rule, f, () => f({ world: this.face, player: this.playerFace, ...more })) } catch (error) { this.fail(rule, error); return undefined } finally { this.depth-- }
  }
  fail(rule: string, error: unknown): void {
    const same = this.problems.find(p => p.rule === rule && String(p.error) === String(error))
    if (same) same.count++
    else this.problems.push({ rule, error, count: 1 })
  }
  rule(x: ThingState | PersonState, name: string): Rule | undefined { return (this.files.kinds.get(x.kind) ?? this.files.characters.get(x.kind))?.on?.[name] }
  tell(x: ThingState | PersonState, name: string, more: object = {}): void {
    if (x === this.s.player || !this.isThere(x)) return
    const f = this.rule(x, name)
    if (f) this.call(`${x.kind}.${name}`, f, { self: this.shapeOf(x), ...more })
  }
  send(x: ThingState | PersonState, event: string): void {
    const events = (this.files.kinds.get(x.kind) ?? this.files.characters.get(x.kind))?.events ?? {}
    const f = events[event]
    if (!f) throw unknown(`event of ${x.kind}`, event, Object.keys(events), { example: `events: { ${event}({ self }) { } }` })
    this.call(`${x.kind}.${event}`, f, { self: this.shapeOf(x) })
  }

  /** Something is heard. `loud` is 1 for the sound as it is. */
  emit(name: string, at: V3, { loud = 1, only_player = false, on, speech = SPOKEN.includes(name), pitch = 1 }: Loud & { pitch?: number } = {}, by: string | null): void {
    if (!this.files.sounds.has(name)) throw unknown("sound", name, [...this.files.sounds.keys()])
    if (on !== undefined) return this.goOn({ name, who: by, at: [...at], loud, only_player, speech, pitch }, on)
    if (!this.s.cutscene?.skipping) host.sound(name, at, loud, speech)
    if (!only_player) this.reach(name, at, loud, by)
  }
  /** Begins or ends a sound that goes on, or changes how loud it is. */
  private goOn(l: Loop, on: boolean): void {
    const key = keyOf(l)
    const was = this.s.loops.find(x => keyOf(x) === key)
    if (was && on) { was.loud = l.loud; was.pitch = l.pitch ?? 1; was.only_player = l.only_player; return }
    if (!was && !on) return
    this.tale(key, `${l.name}${l.who ? ` of ${l.who}` : ` at ${short(l.at)}`} ${on ? "goes on from now" : "ends"}`)
    this.s.loops = on ? [...this.s.loops, l] : this.s.loops.filter(x => x !== was)
  }
  /** Where the sound of a thing or a character comes from. What someone has is where they are. */
  private mouth(x: ThingState | PersonState): V3 {
    const holder = "home" in x && x.holder ? this.person(x.holder) : null
    return holder ? this.pointOn(holder, 1.1) : add(x.at, [0, 0.5, 0])
  }
  private placeOf(l: Loop): V3 {
    const x = l.who === null ? null : this.thing(l.who) ?? this.person(l.who)
    return x ? this.mouth(x) : l.at
  }
  /** Tells someone of sounds that go on when they begin to hear them. */
  private notice(p: PersonState): void {
    if (!this.s.loops.length && !p.loops.length) return
    const known = p.loops
    p.loops = []
    for (const l of this.s.loops) {
      if (l.only_player || l.who === p.name || !this.rule(p, "hear")) continue
      const key = keyOf(l)
      const at = this.placeOf(l)
      const knew = known.includes(key)
      const level = this.hears(p, { at, level: this.levelOf(l) + (knew ? FORGETS : 0) }, key)
      if (level <= 0) continue
      p.loops.push(key)
      if (!knew && !(l.who && p.sees[l.who])) this.hearing(p, l.name, at, l.who, level)
    }
  }
  /** Changes the music. */
  private tune(name: string | null, loud: number, seconds: number): void {
    if (name !== null && !this.files.recordings.has(name)) throw unknown("sound file", name, [...this.files.recordings.keys()], { example: `assets/${name}.ogg` })
    if (name !== this.s.music?.name) this.tale("music", name ? `the music is ${name}` : "the music ends")
    this.s.music = name === null ? null : { name, loud }
    host.music(name, loud, seconds)
  }
  /** Lets characters hear a sound. The engine itself makes the sound of feet as they come down. */
  private reach(name: string, at: V3, loud: number, by: string | null): void {
    const base = this.files.sounds.get(name)!
    this.heard.push({ name, at, level: base + 20 * Math.log10(Math.max(loud, 1e-3)), by })
  }

  // --- What rules hold in their hands

  private check(owner: string, key: string, v: unknown): Data {
    if (v === undefined || typeof v === "function" || typeof v === "symbol" || (typeof v === "number" && !Number.isFinite(v))) throw new Refusal(`${owner}.${key} can't be ${String(v)}: state is plain data`)
    if (v === null || typeof v !== "object") return v as Data
    if (holdsThing(v, 3)) throw new Refusal(`${owner}.${key} can't hold a thing: state is plain data. Keep its name`, { example: `self.${key} = who.name` })
    const odd = noNumber(v)
    if (odd) throw notNumber(`${owner}.${key} gets`, odd)
    // Each place in the state has a state of a kernel for itself.
    if (v instanceof State) return v.copy() as unknown as Data
    return v as Data
  }
  /** Whether a test changed something itself that only the rules can change while someone plays. */
  meddled = false
  private meddle(): void { if (!this.depth) this.meddled = true }
  private note(owner: string, key: string, was: unknown, now: unknown): void { this.meddle(); if (was !== now) this.tale(`${owner}.${key}`, `${owner}.${key} = ${JSON.stringify(now)}`) }
  tale(what: string, text?: string): void { this.story.add(this.s.time, what, text) }
  private makeFace(x: ThingState | PersonState, proto: object): any {
    const face = Object.create(proto, { [STATE]: { value: x } })
    for (const key of Object.keys(x.state)) {
      if (key in proto && !OWN_NAMES.has(key)) throw new Refusal(`the state of ${x.kind} can't have the name "${key}", since every thing has that`, { at: `kinds/${x.kind}`, valid: [`${key}_`, `my_${key}`] })
      Object.defineProperty(face, key, { enumerable: true, get: () => x.state[key], set: v => { this.note(x.name, key, x.state[key], v); x.state[key] = this.check(x.name, key, v) } })
    }
    return Object.preventExtensions(face)
  }

  private makeBodies(): object {
    const w = this
    const me = (o: any): ThingState | PersonState => o[STATE]
    return Object.defineProperties({}, props({
      name: o => me(o).name,
      kind: o => me(o).kind,
      label: o => w.labelOf(me(o)),
      at: o => [...me(o).at],
      area: o => w.map.areaOf(me(o).at),
    }, {
      distance: (o, to) => distance(me(o).at, w.point(to)),
      bearing: (o, of) => { const x = me(o); const [at, front] = "home" in x ? [x.home.at, headingOf(x.home.turn)] : [x.at, x.heading]; return wrapped(headingTo(at, w.point(of)) - front) / RADIANS },
      after: (o, seconds: number, event: string) => {
        const x = me(o)
        const events = (w.files.kinds.get(x.kind) ?? w.files.characters.get(x.kind))?.events ?? {}
        if (!(event in events)) throw unknown(`event of ${x.kind}`, event, Object.keys(events), { example: `events: { ${event}({ self }) { } }` })
        if (w.isThere(x) || !x.spawned) w.s.timers.push({ at: w.s.time + seconds, who: x.name, event })
      },
      send: (o, event: string) => w.send(me(o), event),
      sound: (o, name: string, how?: Loud) => w.emit(name, w.mouth(me(o)), how, me(o).name),
      effect: (o, name: string, how?: EffectLook) => { const x = me(o); w.effect(name, "home" in x ? middleOf(w, x) : w.pointOn(x, 1.1), how) },
    }))
  }
  private makeThings(): object {
    const w = this
    const me = (o: any): ThingState => o[STATE]
    return Object.create(this.body, props({
      is_player: () => false,
      heading: o => degrees(headingOf(me(o).turn)),
      orientation: o => [...me(o).turn],
      shown: o => me(o).shown && !me(o).gone && !me(o).holder,
      removed: o => me(o).gone,
      holder: o => (me(o).holder ? w.faceOf(me(o).holder!) : null),
      speed: o => (isVehicle(w, me(o)) ? speedOf(me(o)) : size3(w.kindOf(me(o)).body === "loose" ? host.where(me(o).slot).speed : me(o).flight?.speed ?? [0, 0, 0])),
      driver: o => { const p = driverOf(w, me(o)); return p && w.shapeOf(p) },
      riders: o => ridersIn(w, me(o)).map(p => w.shapeOf(p)),
      grips: o => gripsOf(w, me(o).name),
      closed: o => ({ ...me(o).cloth?.shut }),
      rests: o => me(o).cloth?.rests ?? (w.kindOf(me(o)).body !== "loose" || size3(host.where(me(o).slot).speed) < STILL),
    }, {
      toWorld: (o, point: V3) => inWorld(me(o), point),
      toLocal: (o, point: V3) => inLocal(me(o), point),
      put: (o, to, how?: Put) => {
        w.meddle()
        const t = me(o), where = w.relation(to)
        if (t.spawned && t.gone) throw new Refusal(`${t.name} was removed, and what was spawned does not come back`, { example: `world.spawn("${t.kind}", { at: self.at })` })
        needWithout(w, t)
        // Something spawned goes right to a point, as fast as that can be, for what moves in each tick.
        if (t.spawned && Array.isArray(where["at"]) && Object.keys(where).every(k => k === "at" || k === "facing" && typeof where["facing"] === "number")) { w.letGo(t); w.place(t, where["at"] as V3, where["facing"] === undefined ? t.turn : byHeading(where["facing"] as number * RADIANS), how?.moves); return }
        const p = w.map.resolve(t.name, t.kind, where)
        const who = w.person(t.holder ?? "")
        w.letGo(t)
        w.place(t, p.at, p.turn, how?.moves)
        if (who) layDown(w, who, t)
      },
      remove: o => { needWithout(w, me(o)); removeThing(w, me(o)) },
      stick: (o, to?) => { const t = me(o); if (!t.gone && !t.holder) stick(w, t, to === undefined || to === null ? null : w.one(to)) },
      show: (o, copies: Copies, how: { model: string }) => w.spread(me(o), copies, how.model),
      push: (o, speed: V3) => w.push(me(o), speed),
      cloth_at: (o, at: ClothPart) => clothAt(w, me(o), at),
      grip: (o, name: string, how: GripDef) => { grip(w, me(o), name, how) },
      release: (o, name?: string) => release(w, me(o).name, name),
      pieces_off: (o, who) => { const p = w.meant(who); if (!p || "home" in p) throw new Refusal(`${me(o).name}.pieces_off wants someone who can wear it`, { example: `${me(o).name}.pieces_off(self)` }); return piecesOff(w, me(o), p) },
    }))
  }
  private makePeople(): object {
    const w = this
    const me = (o: any): PersonState => o[STATE]
    const begin = (o: any, task: Partial<TaskState> & Pick<TaskState, "name">): void => {
      const p = me(o)
      w.tale(`${p.name}.${task.name}`, `${p.name}.${task.name}(${task.who ?? (task.to ? short(task.to) : "")})`)
      p.task = { ...resting(w.s.time), ...task }
      p.looks = null
      p.sneaks = false
      if (p.act && !WHOLE.has(p.act.name)) p.act = null
    }
    const held = (o: any, what: any): string => {
      const t = w.thingOf(what)
      if (t.holder !== me(o).name) throw new Refusal(`${me(o).name} does not have ${t.name}`, { valid: me(o).items, example: `self.pickUp("${t.name}")` })
      return t.name
    }
    return Object.create(this.body, props({
      heading: o => degrees(me(o).heading),
      shown: o => w.isThere(me(o)),
      removed: o => !w.isThere(me(o)),
      on_target: o => isOnTarget(w, me(o)),
      reloads: o => reloads(w, me(o)),
      is_player: o => me(o) === w.s.player,
      facing: o => ahead(me(o).heading, me(o) === w.s.player ? w.s.player.pitch : 0),
      speed: o => { const t = vehicleOf(w, me(o)); return t ? Math.abs(speedOf(t)) : Math.hypot(me(o).speed, me(o).side) },
      climbs: o => { const c = me(o).climbs; return c && w.thing(c.on) ? w.faceOf(c.on) : null },
      swims: o => !!me(o).swims,
      dives: o => me(o).swims?.under === true,
      vehicle: o => { const t = vehicleOf(w, me(o)); return t && w.shapeOf(t) },
      sneaks: o => me(o).sneaks,
      posture: o => me(o).posture,
      items: o => me(o).items.map(n => w.faceOf(n)),
      wears: o => (me(o).clothes?.worn ?? []).map(x => ({ ...x })),
      task: o => me(o).task.name,
      notice: o => me(o).notice,
    }, {
      remove: o => removePerson(w, me(o)),
      push: (o, speed: V3) => { const p = me(o); if (p === w.s.player) host.shove(speed); else p.pushed = add(p.pushed, speed) },
      aim: (o, far?: number) => hitFor(w, aim(w, me(o), far).hit),
      aimAt: (o, what) => {
        const p = me(o), x = what === null ? null : w.one(what)
        p.aim = what === null ? null : { who: x?.name ?? null, to: x ? null : [...w.point(what)] as V3, begun: p.aim ? p.aim.begun : w.s.time, shot: p.aim?.shot ?? -9, kick: p.aim?.kick ?? 0 }
      },
      reload: (o, how?: { seconds?: number }) => reload(w, me(o), how?.seconds),
      shoot: (o, how?: Shot) => hitFor(w, shoot(w, me(o), how)),
      launch: (o, kind: string, speed: number, how?: object) => launch(w, me(o), kind, speed, how as Shot & Record<string, unknown>),
      put: (o, where, how?: Put) => { w.meddle(); const p = me(o); w.comeBack(p); if (p.rides) getOut(w, p, true); w.letGoOf(p); const r = w.resting(p, where); p.at = r.at; p.heading = headingOf(r.turn); p.posture = "stands"; p.seat = p.act = null; if (how?.moves) { if (p === w.s.player) host.stand(p.at); return }; w.puts(p.name); if (p === w.s.player) host.stand(p.at, true) },
      has: (o, what: string) => me(o).items.some(n => n === what || w.thing(n)?.kind === what),
      give: (o, what) => { w.meddle(); w.take(me(o), w.thingOf(what), true) },
      drop: (o, what) => {
        const t = w.thingOf(what)
        if (t.holder !== me(o).name) return
        needWithout(w, t)
        w.letGo(t)
        const at = add(me(o).at, scale(ahead(me(o).heading), 0.5))
        w.place(t, [at[0], host.top([at[0], at[1] + 1, at[2]]) ?? at[1], at[2]], byHeading(me(o).heading))
        layDown(w, me(o), t)
      },
      canSee: (o, what) => w.sees(me(o), what[STATE]) > 0,
      hint: (o, text: string) => { if (me(o) !== w.s.player) return; w.tale(`the player reads "${text}"`); w.s.player.hint = { text, until: w.s.time + HINT_SECONDS } },
      goTo: (o, where, how?: Pace) => begin(o, { name: "goTo", to: w.target(me(o), where), ...pace(how) }),
      follow: (o, who, how?: Pace & { distance?: number }) => begin(o, { name: "follow", who: who[STATE].name, ...pace(how), distance: how?.distance ?? 1.5 }),
      flee: (o, from, how?: { meters?: number }) => begin(o, { name: "flee", from: w.point(from), distance: how?.meters ?? 12, run: true }),
      patrol: (o, spots?: string[], how?: Pace & { wait?: number }) => {
        const p = me(o)
        if (spots) p.route = { spots: [...spots], wait: how?.wait ?? p.route.wait, told: true }
        if (!p.route.spots.length) throw new Refusal(`${p.name} has no spots to patrol`, { example: `${p.name}: put("${p.kind}", { at: "bar", patrol: ["bar", "terrace"] })` })
        for (const x of p.route.spots) w.point(x)
        begin(o, { name: "patrol", step: nearestSpot(w, p), ...pace(how) })
      },
      lookAt: (o, what) => begin(o, { name: "lookAt", from: w.meant(what) ? w.middle(what) : add(w.point(what), [0, Array.isArray(what) ? 0 : 1.4, 0]) }),
      lookAround: (o, seconds: number) => begin(o, { name: "lookAround", until: w.s.time + seconds, heading: me(o).heading }),
      sit: (o, on) => {
        if (!on && !bodyOf(w, me(o))) throw new Refusal(`${me(o).name} needs a thing to sit on. Only animals sit down where they are`, { example: 'self.sit("chair")' })
        if (on && bodyOf(w, me(o))) throw new Refusal(`${me(o).name} is an animal and sits on the ground`, { example: "self.sit()" })
        const seat = on ? w.thingOf(on) : null
        if (seat) needSeat(w.files, seat.kind, w.kindOf(seat), seat.model)
        begin(o, { name: "sit", who: seat?.name ?? null })
      },
      stand: o => begin(o, { name: "stand" }),
      fall: (o, how?: { push?: V3 }) => begin(o, { name: "fall", from: how?.push ?? scale(ahead(me(o).heading), -0.6) }),
      getIn: (o, what) => { const p = me(o), t = w.thingOf(what); if (!isVehicle(w, t)) throw new Refusal(`nobody can get into ${t.name}`, { at: `kinds/${t.kind}`, example: "drives: true" }); if (bodyOf(w, p)) throw noHands(p, "get into something"); if (p === w.s.player) getIn(w, p, t); else begin(o, { name: "getIn", who: t.name }) },
      getOut: o => { const p = me(o); if (p === w.s.player) getOut(w, p, true); else begin(o, { name: "getOut" }) },
      drive: (o, what, along: unknown[], how?: { speed?: number; round?: boolean }) => {
        const t = w.thingOf(what)
        if (!isVehicle(w, t)) throw new Refusal(`${t.name} does not drive`, { at: `kinds/${t.kind}`, example: "drives: true" })
        if (!Array.isArray(along) || !along.length) throw new Refusal("drive needs the points that it goes along", { example: `self.drive("${t.name}", ["street.corner", [12, 0, 4]], { speed: 8 })` })
        if (bodyOf(w, me(o))) throw noHands(me(o), "drive")
        begin(o, driveTask(t.name, along.map(x => [...w.point(x)] as V3), how))
      },
      use: (o, what) => begin(o, { name: "use", who: typeof what === "string" ? what : what[STATE].name }),
      pickUp: (o, what) => {
        const t = w.thingOf(what)
        needHold(w.files, t.kind, w.kindOf(t), t.model)
        begin(o, { name: "pickUp", who: t.name })
      },
      putDown: (o, what, where?) => {
        const p = me(o)
        const name = held(o, what)
        const at = add(p.at, scale(ahead(p.heading), 0.55))
        begin(o, { name: "putDown", what: name, place: where === undefined ? { at: [at[0], host.top([at[0], at[1] + 1.3, at[2]]) ?? at[1], at[2]], turn: byHeading(p.heading) } : w.map.resolve(name, w.thing(name)!.kind, typeof where === "string" || Array.isArray(where) ? { at: where } : where) })
      },
      handOver: (o, what, to) => begin(o, { name: "handOver", what: held(o, what), who: typeof to === "string" ? w.someone(to).name : to[STATE].name }),
      throw: (o, what, at) => {
        if (bodyOf(w, me(o))) throw noHands(me(o), "throw")
        const t = w.thing(held(o, what))!
        if (w.kindOf(t).body !== "loose") throw new Refusal(`${t.name} can't be thrown: its kind ${t.kind} is not loose`, { at: `kinds/${t.kind}`, example: 'body: "loose", carry: true' })
        const x = at && typeof at === "object" && STATE in at ? at[STATE] : typeof at === "string" ? w.thing(at) ?? w.person(at) : null
        begin(o, { name: "throw", what: t.name, to: x ? ("home" in x ? middleOf(w, x) : w.pointOn(x, 1.2)) : [...w.point(at)] as V3 })
      },
      knock: (o, on) => { if (bodyOf(w, me(o))) throw noHands(me(o), "knock"); begin(o, { name: "knock", who: w.thingOf(on).name }) },
      act: (o, gesture: string, how?: { at?: any; seconds?: number; cloth?: readonly ClothCue[] }) => {
        const p = me(o)
        const body = bodyOf(w, p)
        if (body) actOf(body, gesture)
        else if (!isGesture(w, gesture)) throw unknown("gesture", gesture, gestureNames(w))
        const at = how?.at
        const who = typeof at === "string" ? (w.thing(at) ?? w.person(at))?.name ?? null : at && typeof at === "object" && STATE in at ? at[STATE].name as string : null
        const to = at === undefined || who ? null : [...w.point(at)] as V3
        const cup = gesture === "drink" && !body ? inHands(w, p) : null
        if (cup && !factOf(w.files, w.kindOf(cup), cup.model, "rim")) throw new Refusal(`${p.name} has ${cup.name} in their hand, and neither its kind nor its model says how wide the opening is that one drinks from: with \`rim\``, { at: `kinds/${cup.kind}`, example: "rim: 0.08" })
        const seconds = how?.seconds === undefined ? undefined : clamp(how.seconds, 0.3, 1e6)
        if (body && how?.cloth?.length) throw noHands(p, "grip cloth")
        const cloth = how?.cloth?.length ? clothTrack(w, how.cloth, seconds ?? secondsOf(w, gesture)) : undefined
        if (p === w.s.player) startAct(w, p, gesture, { to, about: who, seconds: seconds ?? secondsOf(w, gesture), cloth })
        else begin(o, { name: "act", gesture, who, to, distance: seconds ?? 0, cloth })
      },
      wear: (o, list: readonly WearDef[]) => { w.meddle(); putOn(w, me(o), list) },
      stance: (o, name: string | null, how?: { at?: any }) => {
        const p = me(o)
        if (name === null) { if (p.stance?.to || p.stance?.about) p.looks = null; p.stance = null; return }
        if (bodyOf(w, p)) throw noHands(p, "take a stance")
        if (!isStance(w, name)) throw w.files.clips.has(name)
          ? new Refusal(`the clip ${name} does not say the way that the body goes on in it, which a stance needs`, { example: `ichor add clip FILE name=${name} way=stays`, valid: stanceNames(w) })
          : unknown("stance", name, stanceNames(w))
        const at = how?.at
        const about = typeof at === "string" ? (w.thing(at) ?? w.person(at))?.name ?? null : at && typeof at === "object" && STATE in at ? at[STATE].name as string : null
        p.stance = { name, begun: p.stance?.name === name ? p.stance.begun : w.s.time, about, to: at === undefined || about ? null : [...w.point(at)] as V3 }
      },
      wait: (o, seconds: number) => begin(o, { name: "wait", until: w.s.time + seconds }),
      say: (o, text: string, how?: { seconds?: number }) => { const p = me(o); w.tale(`${p.name} says "${text}"`); p.saying = { text, until: w.s.time + (how?.seconds ?? 1.5 + text.length * 0.055) }; w.emit("voice", w.eyes(p), {}, p.name) },
    }))
  }
  private makePlayer(): any {
    const w = this
    return Object.create(this.personFace, {
      [STATE]: { get: () => w.s.player },
      ...props({
        lit: () => w.s.player.lit,
        runs: () => w.s.player.runs,
        stick: () => ({ x: w.s.pad.stick[0], y: w.s.pad.stick[1] }),
        target: () => (w.s.player.target ? w.faceOf(w.s.player.target) : null),
      }, {
        goTo: (_, where, how?: Pace) => { needsBody(w, "walk"); if (!sendPlayer(w, w.target(w.s.player, where), { near: 0.2, run: how?.run ?? false })) throw new Refusal("the player has no way there", { example: 'player.goTo("bar.middle")' }) },
        say: (_, text: string, how?: { seconds?: number }) => { const p = w.s.player; w.tale(`the player says "${text}"`); p.saying = { text, until: w.s.time + (how?.seconds ?? 1.5 + text.length * 0.055) }; w.emit("voice", w.eyes(p), {}, p.name) },
        isDown: (_, key: string) => {
          const all = Object.keys(w.files.game.keys ?? {})
          if (!all.includes(key)) throw unknown("key of the game", key, all, { at: "game.ts", example: `keys: { ${key}: "click" }` })
          return key in w.s.keys
        },
        amount: (_, key: string) => { const is = w.playerFace.isDown(key) as boolean; return w.s.pad.pulls[key] ?? (is ? 1 : 0) },
        rumble: (_, much = 0.5, seconds = 0.2) => { w.rumble(much, seconds) },
        lookAt: (_, what) => {
          const p = w.s.player
          const way = sub(w.middle(what), w.eyes(p))
          p.heading = headingOfWay(way)
          p.pitch = clamp(Math.atan2(way[1], Math.hypot(way[0], way[2])), -1.5, 1.5)
        },
      }),
    })
  }
  private makeWorld(): any {
    const w = this
    const render = Object.freeze({
      camera(name: string, pose: CameraFrame | null) {
        if (!Object.hasOwn(w.files.game.rendering?.captures ?? {}, name)) throw new Refusal("undeclared capture " + name)
        const views = w.s.captureViews ??= {}
        if (pose) views[name] = cameraValues(pose)
        else delete views[name]
      },
      updateMesh(name: string, positions: readonly Vec3[], normals?: readonly Vec3[]) {
        const part = dynamicPart(w.files.models.get(name))
        if (!part || positions.length !== part.geometry.positions.length) throw new Refusal("updateMesh needs a dynamic model with the same vertex count: " + name)
        const data = deformation(part, positions, normals)
        const meshes = w.s.meshVertices ??= {}
        meshes[name] = data
        host.deform(name, new Float32Array(data).buffer)
      },
      set(name: string, value: number) {
        if (!Object.hasOwn(w.files.game.rendering?.parameters ?? {}, name)) throw new Refusal("undeclared rendering parameter " + name)
        if (typeof value !== "number" || !Number.isFinite(Math.fround(value))) throw new Refusal(name + " needs a finite float")
        const values = w.s.shaderValues ??= {}
        values[name] = value
      },
    })
    return Object.defineProperties({}, props({
      time: () => w.s.time,
      uiTime: () => w.uiTime,
      uiSize: () => layoutSize(...w.size, ui.scale, w.files.game.uiScale),
      dt: () => w.s.dt,
      place: () => w.s.place,
      state: () => w.sharedFace,
      stage: () => w.s.stage,
      ending: () => w.s.ending,
      message: () => { w.reads("message"); return w.s.player.hint && w.s.player.hint.until > w.s.time ? w.s.player.hint.text : null },
      prompt: () => { w.reads("prompt"); return w.prompt() },
      render: () => render,
      camera: () => w.camera,
      pointer: () => { const p = w.s.pointer; return p && { at: p.at && [...p.at], over: p.over && w.faceOf(p.over), moved: [...p.moved] } },
      cutscene: () => w.s.cutscene?.name ?? null,
      dialogue: () => dialogueFace(w),
      lines: () => { w.reads("lines"); return [w.s.player, ...w.s.people].filter(p => p.saying).map(p => ({ who: w.labelOf(p), text: p.saying!.text })) },
      texts: () => w.files.texts.get(ui.language)?.all ?? {},
      modal: () => w.s.screens.modal,
      paused: () => w.s.screens.paused,
      grips: () => gripsOf(w, null),
    }, {
      grip: (_, name: string, how: GripDef) => { const t = grip(w, null, name, how); return t && w.shapeOf(t) },
      release: (_, name?: string) => release(w, null, name),
      snapshot: (_, how?: { exact?: boolean }) => snapshot({ ...w.s, screens: NO_SCREENS }, w.capture(how?.exact ?? w.s.screens.paused)),
      restore: (_, text: string) => {
        const kept = keptIn(text)
        if (!w.files.places.has(kept.state.place)) throw unknown("place", kept.state.place, [...w.files.places.keys()])
        w.pending = { text, kept }
      },
      atEnd: (_, run: () => void) => { w.deferred.push(run) },
      openScreen: (_, name: string) => {
        if (!w.files.screens.get(name)?.modal) throw unknown("modal screen", name, [...w.files.screens].filter(([, def]) => def.modal).map(([n]) => n))
        w.setModal(name)
      },
      closeScreen: () => w.setModal(null),
      quit: () => { w.quit = true },
      thing: (_, name: string) => w.faceOf(name),
      all: (_, kind: string) => [...w.s.things.filter(t => t.kind === kind && !t.gone), ...w.s.people.filter(p => p.kind === kind)].map(x => w.faceOf(x.name)),
      spawn: (_, kind: string, where: SpawnDef) => spawn(w, kind, where),
      ray: (_, from, to, how?: { past?: any; people?: boolean }) => {
        const own = w.one(from), goal = w.one(to)
        const begin = !own ? w.point(from) : "home" in own ? w.middle(own.name) : w.eyes(own)
        const past = [how?.past ?? []].flat().map((x: any) => w.one(x)?.name ?? "")
        const line = to && typeof to === "object" && "along" in to ? { way: unit(to.along as V3), far: (to.meters as number | undefined) ?? FAR } : null
        if (line && !size3(line.way)) throw new Refusal("a line along [0, 0, 0] goes nowhere", { example: "world.ray(self, { along: self.facing, meters: 20 })" })
        if (own) past.push(own.name)
        const people = how?.people ?? true
        return hitFor(w, goal ? traceTo(w, begin, goal, past, people) : trace(w, begin, line ? add(begin, scale(line.way, line.far)) : w.point(to), past, people))
      },
      near: (_, at, meters: number, kind?: string) => around(w, w.one(at) ? w.middle(at) : w.point(at), meters).filter(({ x }) => x.name !== w.one(at)?.name && (kind === undefined || x.kind === kind)).map(({ x }) => w.shapeOf(x)),
      blast: (_, at, how: { meters: number; speed: number }) => blast(w, w.one(at)?.at ?? w.point(at), how).map(x => w.shapeOf(x)),
      isIn: (_, what, area: string) => w.map.isIn(what[STATE].at, area),
      at: (_, where) => w.point(where),
      random: (_, low = 0, high = 1) => low + (high - low) * w.random(),
      pick: (_, list: unknown[]) => { if (!list.length) throw new Refusal("there is nothing to pick from in an empty list"); return list[Math.floor(w.random() * list.length)] },
      sound: (_, name: string, at, how?: Loud) => w.emit(name, w.point(at), how, null),
      effect: (_, name: string, at, how?: EffectLook) => w.effect(name, w.point(at), how),
      light: (_, at: V3) => host.light(at, w.s.player.heading),
      win: (_, text = "") => { w.meddle(); w.end("won", text) },
      lose: (_, text = "") => w.end("lost", text),
      goTo: (_, place: string, how?: { at?: string }) => {
        if (!w.files.places.has(place)) throw unknown("place", place, [...w.files.places.keys()])
        const spots = how?.at === undefined ? [] : spotsOf(w.files, place)
        if (how?.at !== undefined && !spots.includes(how.at)) throw unknown(`spot in ${place}`, how.at, spots)
        w.s.next = { place, ...how }
      },
      restart: () => { w.s.next = { place: w.s.place, anew: true } },
      speed: (_, times: number, how?: { seconds?: number }) => setPace(w, times, how),
      play: (_, name: string) => playCutscene(w, name),
      talk: (_, name: string) => talk(w, name),
      look: (_, look) => { const more = typeof look === "string" ? { from: look } : look; w.s.look = bothLooks(w.s.look ?? {}, more); host.look(more) },
      music: (_, name: string | null, how?: { loud?: number; seconds?: number }) => w.tune(name, how?.loud ?? 1, how?.seconds ?? SOFT),
      log: (_, ...what: unknown[]) => w.log(what.map(inWords).join(" ")),
    }))
  }
  private readonly camera: object = cameraFace(this)
  // Restart and snapshot restore can replace the shared state of this world.
  private shared?: { target: WorldState["shared"]; face: WorldState["shared"] }
  private get sharedFace(): WorldState["shared"] {
    const target = this.s.shared
    if (this.shared?.target === target) return this.shared.face
    const w = this
    const face = new Proxy(target, {
      set(all, key, v) { w.note("world.state", key as string, all[key as string], v); all[key as string] = w.check("state", key as string, v); return true },
    })
    this.shared = { target, face }
    return face
  }

  log(text: string): void { this.logs.push(text); host.log(text) }
  /** The places that were won since the first one began. */
  readonly won = new Set<string>()
  end(stage: "won" | "lost", text: string): void {
    if (this.s.stage !== "play") return
    this.s.stage = stage
    // The world stands still from here on, so a cutscene or a dialogue would stay on the screen in place of what the game shows at its end.
    if (this.s.cutscene || this.s.talk) { this.s.cutscene = this.s.talk = this.filming = null; turnFrom(this, 0) }
    if (stage === "won") this.won.add(this.s.place)
    this.s.ending = text
    this.tale(stage, `the game is ${stage}${text ? `: ${text}` : ""}`)
  }

  // --- Things

  /** The number of a thing, or -1 for a character. */
  numberOf(name: string): number { return this.byName.get(name)?.slot ?? -1 }
  someone(name: string): PersonState {
    const p = this.person(name)
    if (!p) throw unknown("character", name, ["player", ...this.s.people.map(x => x.name)])
    return p
  }
  thingOf(what: any): ThingState {
    if (typeof what === "string") { const t = this.thing(what); if (t) return t; throw unknown("thing", what, this.s.things.map(t => t.name)) }
    const t = what[STATE]
    if (!t || !("home" in t)) throw new Refusal(`${inWords(what)} is no thing that can be held`)
    return t
  }
  private target(p: PersonState, where: any): V3 {
    if (typeof where === "string" || Array.isArray(where)) return [...this.point(where)] as V3
    return this.map.resolve(p.name, p.kind, where).at
  }
  /** The characters and things that were put where they are since the engine heard of them last, and did not go there. */
  placed = new Set<string>()
  /** The same since the camera looked last, with the player. Someone who gets into a car or out of it is not among them: the camera goes along. */
  was_put = new Set<string>()
  puts(name: string): void { this.placed.add(name); this.was_put.add(name) }
  /** Puts a thing somewhere, with its pose beside that. One that `moves` goes there, with what is in its way. */
  place(t: ThingState, at: V3, turn: Q4, moves = false): void {
    if (!moves) this.puts(t.name)
    t.home = { at: [...at], turn: [...turn] }
    t.gone = false
    t.flight = t.stuck = null
    host.body(t.slot, bodyFor(this.kindOf(t), t))
    this.settle(t, !moves)
    lay(this, t)
  }
  /** Changes the speed of something loose, or of something that flies. */
  push(t: ThingState, speed: V3): void {
    if (t.holder || t.gone) return
    if (this.kindOf(t).body !== "flying") return host.push(t.slot, speed)
    t.flight = { speed: add(t.flight?.speed ?? [0, 0, 0], speed), by: t.flight?.by ?? null }
    t.stuck = null
  }
  /** Lets a character fall with a push. */
  fall(p: PersonState, push: V3): void { if (p.rides) getOut(this, p, true); if (p.climbs) { this.letGoOf(p); p.at[1] = host.open(p.at[0], p.at[2]) ?? p.at[1] } p.task = { ...resting(this.s.time), name: "fall", from: push }; p.act = null; p.sneaks = false }
  /** Someone does not climb any more, because they are put somewhere else or fall. */
  letGoOf(p: PersonState): void { if (!p.climbs) return; p.stance = p.climbs.before; p.climbs = null; if (p === this.s.player) host.ride(null) }
  /** Puts a character of the place back that a rule took away. */
  comeBack(p: PersonState): void {
    if (this.isThere(p)) return
    if (p.spawned) throw new Refusal(`${p.name} was removed, and those who were spawned do not come back`, { example: `world.spawn("${p.kind}", { in: "yard" })` })
    this.s.removed = this.s.removed.filter(x => x !== p)
    this.s.people = [...this.s.people, p]
    this.know(p)
    this.mapIn(p)
  }
  /** Stops showing copies. */
  clearCopies(t: ThingState): void { for (const model of Object.keys(t.copies)) this.spread(t, NO_COPIES, model) }
  /** Gives someone a thing into their hand, or into their pockets, where what is in their hand stays there. */
  take(who: PersonState, t: ThingState, pocket = false): void {
    if (t.holder === who.name) return
    if (t.spawned && t.gone) throw new Refusal(`${t.name} was removed, and what was spawned does not come back`, { example: `world.spawn("${t.kind}", { at: self.at })` })
    if (!this.isThere(who)) throw new Refusal(`${who.name} was removed and can't have ${t.name}`)
    if (t.cloth) throw new Refusal(`${t.name} is a cloth, which nobody carries as a thing: a grip holds it, and people wear those that are garments`, { example: `world.thing("${t.name}").grip("hand", { at: [0, 1, 0], by: player })` })
    needHold(this.files, t.kind, this.kindOf(t), t.model)
    const before = this.person(t.holder ?? "")
    this.letGo(t)
    t.gone = false
    t.flight = t.stuck = null
    t.holder = who.name
    if (pocket) who.items.unshift(t.name)
    else who.items.push(t.name)
    host.body(this.number(t), 0)
    // The last one that the engine hears of is in the hand.
    for (const name of pocket ? who.items : [t.name]) host.hold(this.numberOf(name), who === this.s.player ? 1 : 2 + who.slot)
    this.tale(`${who.name} takes ${t.name}`)
    if (before) handOn(this, before, who, t)
    this.tell(t, "taken", { by: this.faceOf(who.name) })
  }
  /** Shows copies of a model for a thing. */
  spread(t: ThingState, copies: Copies, model: string): void {
    if (t.spawned && t.gone && copies.count) return
    const { shows = [] } = this.kindOf(t)
    if (copies.count && !shows.includes(model)) throw new Refusal(`${t.kind} can't show copies of ${model}, since its file does not say that it does`, { at: `kinds/${t.kind}.ts`, example: `shows: ${JSON.stringify([...shows, model])}` })
    t.showed[model] = [this.s.tick, t.showed[model]?.[0] ?? -1]
    if (copies.count) t.copies[model] = new Uint32Array(copies.bytes, 0, 1)[0]! >>> 31 ? new Copies(copies.count, copies.bytes.slice(0)) : copies
    else delete t.copies[model]
    host.copies(this.number(t), model, copies.bytes)
  }
  /** Begins an effect that is over by itself. */
  effect(name: string, at: V3, look: EffectLook = {}): void { this.addEffect(newEffect(name, look, { id: ++this.s.effects_made, thing: null, at, begun: this.s.time }, false)) }
  private addEffect(e: EffectState): void {
    if (!this.files.game.effects) throw new Refusal(`there is no ${e.name} in this game, since game.ts does not say that it has effects`, { at: "game.ts", example: "effects: true" })
    const all = this.s.effects
    all.push(e)
    if (all.length > MOST_EFFECTS) all.splice(Math.max(all.findIndex(x => x.until !== null), 0), 1)
    this.news = true
  }
  /** Lets an effect go on at a thing until the next time with another one, or with none. */
  letBurn(t: ThingState, want: string | PoseEffect | null): void {
    const as = want === null ? null : typeof want === "string" ? want : JSON.stringify(want)
    if (as === (t.effect?.as ?? null)) return
    const was = this.s.effects.find(e => e.id === t.effect?.id)
    if (was) was.until = this.s.time
    this.news = true
    t.effect = null
    if (want === null) return
    const { name, at, ...look } = typeof want === "string" ? { name: want } as PoseEffect : want
    const size = this.map.sizeOf(t.model)
    const e = newEffect(name, look, { id: ++this.s.effects_made, thing: t.name, at: at ?? [0, this.modelOf(t)?.top ?? size[1], 0], begun: this.s.time }, true, Math.min(size[0], size[2]))
    this.addEffect(e)
    t.effect = { as: as!, id: e.id }
  }
  /** Tells the engine of the effects that are there now, when others are than the last time. */
  tellEffects(always = false): void {
    const s = this.s
    if (s.effects.some(e => isOver(e, s.time))) { s.effects = s.effects.filter(e => !isOver(e, s.time)); this.news = true }
    if (!this.news && !always) return
    this.news = false
    host.effects(s.time, s.effects.map(e => ({ ...e, thing: e.thing === null ? null : this.numberOf(e.thing) })))
  }
  /** Ends the sounds that go on at something. */
  quiet(who: string): void { this.s.loops = this.s.loops.filter(l => l.who !== who) }
  letGo(t: ThingState): void {
    if (!t.holder) return
    const p = this.person(t.holder)
    if (p) p.items = p.items.filter(n => n !== t.name)
    if (p?.clothes?.worn.some(x => x.thing === t.name)) p.clothes = { worn: p.clothes.worn.filter(x => x.thing !== t.name), told: true }
    t.holder = null
    host.hold(this.number(t), 0)
  }
  /** Someone has a garment on that was a thing in the place. */
  dressIn(p: PersonState, t: ThingState): void {
    t.flight = t.stuck = null
    t.holder = p.name
    host.body(this.number(t), 0)
    this.tale(`${p.name} puts ${t.name} on`)
  }
  /** A garment is a thing in the place again. It is where they are and lies as it did, so the engine hears of no new place. */
  comeOff(p: PersonState, t: ThingState): void {
    t.holder = null
    t.at = [...p.at]
    t.home = { at: [...p.at], turn: byHeading(p.heading) }
    host.body(this.number(t), bodyFor(this.kindOf(t), t))
    this.tale(`${p.name} takes ${t.name} off`)
  }
  /** Moves a thing to where its home and its pose have it, or puts it there. */
  private settle(t: ThingState, placed = false): void {
    const [turn, tilt, right, up, front, roll = 0, sx = 1, sy = 1, sz = 1, px = 0, py = 0, pz = 0] = t.pose.now as [number, number, number, number, number, ...number[]]
    const parent = t.parent ? this.thing(t.parent) : null
    const origin = parent ?? t.home
    const pivot: V3 = [px, py, pz]
    const own = rotation(tilt, turn, roll)
    const stretch: V3 = [sx, sy, sz]
    if (parent?.basis || sx !== 1 || sy !== 1 || sz !== 1) {
      const column = (v: V3): V3 => parent?.basis
        ? turned(inverseTurn(own), linear(parent.basis, turned(own, v))) : v
      t.basis = [column([sx, 0, 0]), column([0, sy, 0]), column([0, 0, sz])]
    } else delete t.basis
    const was = { at: t.at, turn: t.turn }
    const riders = this.s.people.length && this.s.tick ? ridersOf(this, t) : []
    t.turn = times(origin.turn, own)
    const local = add(sub(pivot, turned(own, product(pivot, stretch))), [right, up, -front])
    t.at = add(origin.at, turned(origin.turn, linear(parent?.basis, local)))
    host.put(this.number(t), t.at, t.turn, placed)
    if (!placed && this.s.people.length && this.s.tick && !t.holder && t.shown && (this.kindOf(t).body ?? "still") === "still") takeAlong(this, t, was, riders)
  }
  private readonly styled = new Map<number, { model: string; data: number[] }>()
  /** Resolve children after every parent has its new pose, independent of declaration order. */
  private attachments(placed = false): void {
    const done = new Set<ThingState>(), visiting = new Set<ThingState>()
    const resolve = (t: ThingState): void => {
      if (done.has(t) || t.gone) return
      if (visiting.has(t)) throw new Refusal("cyclic pose.parent at " + t.name)
      if (t.parent) {
        const parent = this.thing(t.parent)
        if (!parent) throw new Refusal(t.name + " has an unknown pose.parent " + t.parent, { at: `kinds/${t.kind}.ts` })
        visiting.add(t)
        resolve(parent)
        visiting.delete(t)
        this.settle(t, placed)
      }
      if (t.appearance) {
        const data = [...(t.basis ?? identity).flat(), ...t.appearance], last = this.styled.get(t.slot)
        if (!last || last.model !== t.model || data.some((x, i) => x !== last.data[i])) {
          host.appearance(t.slot, data)
          this.styled.set(t.slot, { model: t.model, data })
        }
      }
      done.add(t)
    }
    for (const t of this.s.things) if (t.parent || t.appearance) resolve(t)
  }
  /** Everyone and everything was put where they are now. */
  private allPlaced(): void { for (const x of [...this.s.people, ...this.s.things]) this.puts(x.name) }
  /**
   * Tells the engine, which has all things as the place put them, how they are in a state that goes on. They are `placed` there when that state is a
   * saved one, and not when the files of the game changed around them.
   */
  resettle(placed: boolean): void {
    this.styled.clear()
    this.fillHands()
    if (placed) this.allPlaced()
    for (const p of this.s.removed) host.away(p.slot)
    for (const t of this.s.things) {
      const way = this.def.things[t.name]?.where["way"] as unknown[] | undefined
      if (t.track) { if (way) resume(this, t, way, this.travelOf(t) ?? { speed: 0 }); else t.track = null }
      // The engine has it as its kind says, and the pose may say otherwise.
      if (t.cloth) showCloth(this, t, {}, true)
      this.ask(t)
      showModel(t)
      host.body(t.slot, bodyFor(this.kindOf(t), t))
      if (!t.holder && !t.gone) this.settle(t, true)
    }
    this.attachments(placed)
    for (const [name, model] of this.files.models) {
      const part = dynamicPart(model)
      if (!part) continue
      const data = this.s.meshVertices?.[name] ?? deformation(part, part.geometry.positions, part.geometry.normals)
      host.deform(name, new Float32Array(data).buffer)
    }
    tellGrips(this, true)
  }
  /** What a rule gives back, or nothing when there is a number in it that is none. Things stay as they are then. */
  private given<T>(rule: string, f: Function, got: T): T | undefined {
    const odd = noNumber(got)
    if (odd) this.fail(rule, notNumber(`${rule} gives`, odd, { at: lineOf(f) }))
    return odd ? undefined : got
  }
  /** Moves things to the pose that their state asks for. */
  pose(t: ThingState): void {
    const want = this.ask(t)
    if (want?.play !== undefined) {
      t.played = (t.played ?? 0) + want.play * this.s.dt
      if (!host.play(t.slot, t.played)) this.fail(`${t.kind}.pose`, this.noClips(t))
    }
    const p = t.pose
    // While someone is in its way, its time stands still.
    const waits = this.s.time < t.held
    if (waits) p.begun += this.s.dt
    const goes = waits ? t.track !== null : !t.gone && !t.holder && this.travel(t)
    if (p.now.every((x, i) => x === p.to[i])) { if (goes && !t.parent) this.settle(t); return }
    const part = p.seconds > 0 ? clamp((this.s.time - p.begun) / p.seconds, 0, 1) : 1
    const eased = part * part * (3 - 2 * part)
    p.now = part >= 1 ? [...p.to] : p.from.map((x, i) => x + (p.to[i]! - x) * eased)
    if (!t.parent) this.settle(t)
  }
  /** Shows what a pose says of a cloth. Tells whether the pose is one that the thing can have. */
  private wears(t: ThingState, want: Pose): boolean {
    try {
      posed(t, want)
      showCloth(this, t, want)
      return true
    } catch (e) { this.fail(`${t.kind}.pose`, e); return false }
  }
  /** Why nothing of a thing plays: its model names none of the clips of its file. */
  private noClips(t: ThingState): Refusal {
    const there = this.files.clips_there.get(t.model) ?? []
    return new Refusal(`${t.name} can't play: ${there.length ? `its model ${t.model} doesn't say which clips of its file that runs` : `there are no clips in the file of its model ${t.model}`}`, { at: `assets/${t.model}`, valid: [...there], example: `clips: ["${there[0] ?? "turn"}"]` })
  }
  /** Asks the kind of a thing for its pose, and shows all of it that takes no time. */
  private ask(t: ThingState): Pose | undefined {
    const def = this.kindOf(t)
    if (!def.pose || t.gone) return undefined
    const want = this.given(`${t.kind}.pose`, def.pose, this.call(`${t.kind}.pose`, def.pose, { self: this.shapeOf(t) }) as Pose | undefined)
    if (want) {
      if (!this.wears(t, want)) return undefined
      const slide = want.slide ?? [0, 0, 0], local = want.local ?? [0, 0, 0]
      const baseModel = this.modelOf(t), wide = baseModel?.size[0] ?? 0
      const pivot = want.pivot ?? [baseModel?.hinge === "left" ? wide / 2 : baseModel?.hinge === "right" ? -wide / 2 : 0, 0, 0]
      const [x, y, z] = want.rotation ?? [want.tilt ?? 0, want.turn ?? 0, want.roll ?? 0]
      const to = [y, x, slide[0] + local[0], slide[1] + local[1], slide[2] - local[2], z, ...scaleOf(want.scale), ...pivot]
      const detached = t.parent && !want.parent
      t.parent = want.parent ?? null
      if (want.scale !== undefined || t.parent || t.appearance || want.shaderData || want.renderTag !== undefined || want.layers !== undefined) t.appearance = attributes(want)
      const p = t.pose
      if (p.now.length < to.length) p.now.push(...restPose().slice(p.now.length))
      if (detached) this.settle(t)
      if (to.some((x, i) => x !== p.to[i])) t.pose = { now: p.now, from: [...p.now], to, begun: this.s.time, seconds: this.s.tick ? want.seconds ?? 0 : 0 }
      const shown = want.shown ?? true
      if (shown !== t.shown) {
        t.shown = shown
        if (!t.holder) host.body(t.slot, bodyFor(def, t))
      }
      try { this.letBurn(t, shown ? want.effect ?? null : null) } catch (e) { this.fail(`${t.kind}.pose`, e) }
      t.own_light = want.lit !== undefined
      const [model, lit] = [want.model ?? t.model, want.lit ?? (this.kindOf(t).drives ? t.lit : true)]
      if (model !== t.model || lit !== t.lit) {
        t.model = model
        t.lit = lit
        if (!showModel(t)) this.fail(`${t.kind}.pose`, new Refusal(`${t.name} can't have the model ${model}, since the file of its kind does not say that it does`, { at: `kinds/${t.kind}.ts`, example: `forms: ${JSON.stringify([...def.forms ?? [], model])}` }))
      }
    }
    return want
  }

  /** Moves a thing on along the way that the place gave it. */
  private travel(t: ThingState): boolean {
    const way = this.def.things[t.name]?.where["way"] as unknown[] | undefined
    if (!way) return false
    t.track ??= trackOf(this, t, way)
    const how = this.travelOf(t)
    return how ? goOn(this, t, how, this.s.dt) : false
  }
  travelOf(t: ThingState): Travel | undefined {
    const { travel } = this.kindOf(t)
    return travel ? this.given(`${t.kind}.travel`, travel, this.call(`${t.kind}.travel`, travel, { self: this.faceOf(t.name) }) as Travel | undefined) : { speed: 1 }
  }
  /** A thing that moves presses someone against something: it stops, or its rule tells what happens. */
  press(t: ThingState, who: PersonState): void {
    if (!this.rule(t, "crush")) return giveWay(this, t)
    const pair = `${who.name} ${t.name} crush`
    this.touches.add(pair)
    if (!this.s.touching.includes(pair)) this.tell(t, "crush", { by: this.faceOf(who.name) })
  }

  /** The things without any one of which there would be a way. */
  blockers(from: V3, to: V3): string[] {
    const out: string[] = []
    for (const t of this.s.things) {
      if (t.gone || t.holder || !t.shown || (this.kindOf(t).body ?? "still") !== "still") continue
      const n = this.number(t)
      host.body(n, 0)
      if (host.way(from, to)) out.push(t.name)
      host.body(n, 1)
      host.put(n, t.at, t.turn)
    }
    return out
  }

  // --- Senses

  eyes(p: PersonState): V3 { return add(p.at, [0, this.tall(p), 0]) }
  private tall(p: PersonState): number { const body = bodyOf(this, p); return body ? eyesOf(p, body) : p.rides && (p.rides.seat === 0 || p === this.s.player) ? seatedEyes(this, p) : p === this.s.player ? this.s.player.height : this.built(p).eyes * (p.posture === "lies" ? EYES_LYING : p.posture === "sits" ? EYES_SITTING : p.sneaks ? EYES_LOW : 1) }
  /** How high someone and their eyes are when they stand. */
  built(p: PersonState): { height: number; eyes: number } { return builtAs(this.files, p === this.s.player ? this.figure : this.characterOf(p).figure) }
  /** How large someone is beside `ANYBODY`. */
  sizeOf(p: PersonState): number { return this.built(p).height / ANYBODY.height }
  /** A point on someone that is `high` meters above the feet of `ANYBODY` who stands: lower on who is smaller, sits or lies. */
  pointOn(p: PersonState, high: number): V3 { return add(p.at, [0, this.tall(p) * high / ANYBODY.eyes, 0]) }
  /** How far the top of someone's head is above their place now. */
  topOf(p: PersonState): number { const { height, eyes } = this.built(p); return this.tall(p) + height - eyes }
  /** How well someone makes something out, from 0 for not at all to 1. */
  sees(who: PersonState, what: ThingState | PersonState): number {
    const def = who === this.s.player ? null : this.characterOf(who)
    if (def?.sight === false || who.posture === "lies" || (what === this.s.player && isBodiless(this))) return 0
    const far = def?.sight?.far ?? 14
    const wide = (def?.sight?.wide ?? 120) * RADIANS
    const from = this.eyes(who)
    const person = !("home" in what)
    const height = person ? this.tall(what) : 0.1
    const top = add(what.at, [0, height, 0])
    const way = sub(top, from)
    const d = size3(way)
    if (d > far) return 0
    const off = Math.acos(clamp(dot(unit([way[0], 0, way[2]]), ahead(who.heading)), -1, 1))
    if (off > wide / 2 && d > 0.6) return 0
    const past = person ? -1 : this.number(what)
    const free = (to: V3): boolean => host.ray(from, to, past) === null
    if (!free(top) && !(person && free(add(what.at, [0, height * 0.6, 0])))) return 0
    const lit = what === this.s.player ? this.s.player.lit : lightness(host.light(add(what.at, [0, height * 0.7, 0]), this.s.player.heading))
    const near = 1 - (d / far) * 0.85
    const edge = 1 - 0.7 * (off / (wide / 2))
    const low = person && what.sneaks ? 0.7 : 1
    return clamp(near * Math.max(edge, 0.3) * low * Math.max(lit, d < 1.5 ? 0.5 : 0), 0, 1)
  }
  /** How loud a sound that goes on is a meter away. */
  private levelOf(l: Loop): number { return this.files.sounds.get(l.name)! + 20 * Math.log10(Math.max(l.loud, 1e-3)) }
  /** The decibels that come to someone from a sound, or -Infinity when they are too few for a silent night. */
  private arriving(who: PersonState, ear: V3, sound: { at: V3; level: number }): number {
    let d = distance(ear, sound.at), level = sound.level
    if (level - 20 * Math.log10(Math.max(d, 1)) < FAINT) return -Infinity
    // What is on the floor sounds from just above it, so that the floor is not in between.
    if (host.ray(ear, add(sound.at, [0, 0.25, 0]))) {
      // Around the corner and through the door, or dampened by the wall.
      const way = host.way(who.at, sound.at)
      let around = Infinity
      if (way) { around = 0; let from = who.at; for (const p of way) { around += flat(from, p); from = p } }
      if (around < d * 3) { d = Math.max(around, d); level -= 6 } else level -= 25
    }
    return level - 20 * Math.log10(Math.max(d, 1))
  }
  /** How loud something is where someone stands, from 0 for not to be heard to 1. `own` is the key of a sound that goes on, which does not cover itself. */
  private hears(who: PersonState, sound: { at: V3; level: number }, own?: string): number {
    const good = who.posture === "lies" ? 0 : this.characterOf(who).hearing ?? 1
    if (good <= 0) return 0
    const ear = this.eyes(who), level = this.arriving(who, ear, { at: sound.at, level: sound.level + 20 * Math.log10(good) })
    if (level <= FAINT) return 0
    // Rain, wind, water and machines cover what is much quieter than they are.
    let noise = 10 ** (host.noise(ear) / 10)
    for (const l of this.s.loops) if (!l.only_player && l.who !== who.name && keyOf(l) !== own) noise += 10 ** (this.arriving(who, ear, { at: this.placeOf(l), level: this.levelOf(l) }) / 10)
    return clamp((level - Math.max(FAINT, 10 * Math.log10(noise) - COVERS)) / CLEAR, 0, 1)
  }
  private listen(): void {
    const all = this.heard
    this.heard = []
    for (const sound of all) {
      for (const p of this.s.people) {
        if (sound.by === p.name || !this.rule(p, "hear")) continue
        const by = sound.by ? this.person(sound.by) ?? this.thing(sound.by) : null
        if (sound.name === "steps" && by !== this.s.player) continue
        if (by && p.sees[by.name]) continue
        const level = this.hears(p, sound)
        if (level <= 0) continue
        this.hearing(p, sound.name, sound.at, sound.by, level)
      }
    }
  }
  private hearing(p: PersonState, name: string, at: V3, by: string | null, level: number): void {
    this.tale(`${p.name} hears ${name}`, `${p.name} hears ${name}${by ? ` of ${by}` : ""} at ${short(at)}, level ${level.toFixed(2)}`)
    this.tell(p, "hear", { sound: { name, at: [...at], area: this.map.areaOf(at), level, by: by && (this.person(by) ?? this.thing(by)) ? this.faceOf(by) : null } })
  }
  private watch(p: PersonState, dt: number): void {
    const def = this.characterOf(p)
    if (def.sight === false) return
    const look = (x: ThingState | PersonState, clear: number): void => {
      const had = p.sees[x.name]
      if (clear > 0) {
        if (had) { had.last = [...x.at]; had.gone = 0; if (x === this.s.player) p.notice = 1; return }
        if (x === this.s.player) { p.notice = Math.min(p.notice + clear * dt * 3, 1); if (p.notice < 1) return }
        p.sees[x.name] = { last: [...x.at], gone: 0 }
        this.tale(`${p.name} sees ${x.name}`, `${p.name} sees ${x.name} from ${distance(p.at, x.at).toFixed(1)} m`)
        this.tell(p, "see", { who: this.faceOf(x.name) })
        return
      }
      if (had) {
        had.gone += dt
        if (had.gone < 1) return
        delete p.sees[x.name]
        this.tale(`${p.name} loses sight of ${x.name}`)
        this.tell(p, "lose", { who: this.faceOf(x.name), last: [...had.last] })
      }
      if (x === this.s.player) p.notice = Math.max(p.notice - dt * 0.25, 0)
    }
    look(this.s.player, this.sees(p, this.s.player))
    for (const kind of def.notices ?? []) {
      for (const t of this.s.things) if (t.kind === kind && t.shown && !t.gone && !t.holder) look(t, this.sees(p, t))
      for (const o of this.s.people) if (o.kind === kind && o !== p) look(o, this.sees(p, o))
    }
  }

  // --- The player

  /** What the player looks at and can use. */
  private aim(): string | null {
    const p = this.s.player
    if (p.rides || p.climbs) return null
    if (!this.eyed) return aimAround(this)
    const from = this.eyes(p)
    const look = ahead(p.heading, p.pitch)
    let best: string | null = null
    let most = -1
    const reach = this.hands.reach
    // `near_side` is where a hand gets first, which is in the way of less than the middle is, such as in a safe.
    const consider = (x: ThingState | PersonState, middle: V3, wide: number, near_side = middle): void => {
      const way = sub(middle, from)
      const d = size3(way)
      if (d > reach + wide) return
      // Something large is met by a look at any part of it.
      const near = Math.max(dot(way, look), 0)
      const miss = Math.max(size3(sub(way, scale(look, near))) - wide * 0.6, 0)
      const cos = Math.cos(Math.atan2(miss, Math.max(near, 0.05)))
      // Of two that are looked at, the smaller one counts, such as a book on a table that opens.
      const score = cos - wide * 0.02
      if (near <= 0 || cos <= AIM || score <= most) return
      const past = "home" in x ? this.number(x) : -1
      const free = (to: V3, less: number): boolean => { const hit = host.ray(from, to, past); return !hit || (1 - hit.share) * distance(from, to) <= less }
      if (!free(middle, wide + 0.1) && !free(near_side, 0.05)) return
      if (this.hint(x) === null) return
      most = score
      best = x.name
    }
    for (const t of this.s.things) {
      if (t.holder || t.gone || !t.shown) continue
      const def = this.kindOf(t)
      if (!def.carry && !def.on?.["use"] && !def.drives && !def.climb) continue
      const size = this.map.sizeOf(t.model)
      if (flat(t.at, from) > reach + Math.max(size[0], size[2])) continue
      const [x, y, z] = turned([-t.turn[0], -t.turn[1], -t.turn[2], t.turn[3]], sub(from, t.at))
      const near_side = add(t.at, turned(t.turn, [clamp(x, -size[0] / 2, size[0] / 2), clamp(y, 0, size[1]), clamp(z, -size[2] / 2, size[2] / 2)]))
      // Something as large as a car is looked at wherever a look meets it.
      const met = def.drives || def.climb ? sub(add(from, scale(look, reach * 0.6)), t.at) : null
      const there = met && turned([-t.turn[0], -t.turn[1], -t.turn[2], t.turn[3]], met)
      consider(t, there ? add(t.at, turned(t.turn, [clamp(there[0], -size[0] / 2, size[0] / 2), clamp(there[1], 0, size[1]), clamp(there[2], -size[2] / 2, size[2] / 2)])) : add(t.at, turned(t.turn, [0, size[1] / 2, 0])), Math.min(Math.hypot(...size) / 2, 0.8), near_side)
    }
    for (const q of this.s.people) if (this.rule(q, "use") && flat(q.at, from) < reach + 0.4) consider(q, this.pointOn(q, 1.2), 0.4)
    return best
  }
  private prompt(): string | null {
    const x = this.s.stage === "play" && this.s.player.target ? this.thing(this.s.player.target) ?? this.person(this.s.player.target) : null
    return x && this.hint(x)
  }
  /** Whether something is still on the way to its pose. */
  turns(): boolean { return this.s.things.some(t => !t.gone && t.pose.now.some((x, i) => x !== t.pose.to[i])) }
  labelOf(x: ThingState | PersonState): string {
    if (x === this.s.player) return this.files.game.player?.label ?? "You"
    const label = (this.files.kinds.get(x.kind) ?? this.files.characters.get(x.kind))?.label
    return (typeof label === "function" ? this.call(`${x.kind}.label`, label, {}) as string | undefined : label) ?? words(x.kind)
  }
  /** What using something does now, in words, or null while it has no use. */
  hint(x: ThingState | PersonState): string | null {
    const def = this.files.kinds.get(x.kind) ?? this.files.characters.get(x.kind)!
    if (def.hint) return (this.call(`${x.kind}.hint`, def.hint, { self: this.faceOf(x.name) }) as string | null | undefined) ?? null
    if ("home" in x && isVehicle(this, x) && !this.rule(x, "use")) return seatLeft(this, x) === null ? null : `Get into the ${this.labelOf(x)}`
    if ("climb" in def && def.climb && !this.rule(x, "use")) return `Climb the ${this.labelOf(x)}`
    return `${"carry" in def && def.carry ? "Take" : "Use"} the ${this.labelOf(x)}`
  }
  private play(given: Input): void {
    const p = this.s.player
    point(this, given)
    this.eyed = !looksOn(this) || given.by_yaw === true
    if (isBodiless(this)) { if (!this.s.cutscene && !this.s.talk) pan(this, given); return }
    if (p.rides) { ride(this, given); return }
    const i = steer(this, given)
    if (i !== given) { p.heading = i.yaw; p.pitch = clamp(i.pitch, -1.5, 1.5) }
    const h = this.hands
    if (p.recoil > 1e-5 || p.settles > 1e-5) {
      const up = p.recoil * (1 - Math.exp(-50 * i.dt)), back = p.settles * (1 - Math.exp(-7 * i.dt))
      p.recoil -= up
      p.settles += up * 0.8 - back
      p.pitch = clamp(p.pitch + up - back, -1.5, 1.5)
    }
    if (climb(this, given) || (i.jump && pullUpHere(this, p.swims ? Math.max(h.pulls_up, 1.7) : h.pulls_up))) return
    p.sneaks = i.sneak && !p.swims
    p.runs = i.run && !i.sneak && i.ahead > 0
    const want = add(scale(ahead(p.heading), i.ahead), scale(ahead(p.heading + Math.PI / 2), i.side))
    const much = Math.min(size3(want), 1)
    const pace = Math.min(p.sneaks ? h.sneak : p.runs ? h.run : i.ahead < 0 ? h.walk * 0.8 : h.walk, mostOf(p)) * much
    const way = scale(unit(want), pace)
    const goal = p.swims ? eyesIn(i.sneak || much > 0) * this.sizeOf(p) : this.built(p).eyes * ((p.stance ? STANCES[p.stance.name]?.eyes : null) ?? (p.sneaks ? EYES_LOW : 1))
    p.height += (goal - p.height) * (1 - Math.exp(-10 * i.dt))
    const r = host.walk(way[0], way[2], i.jump && !p.swims ? 1 : 0, p.height, i.dt, i.sneak, p.sneaks, this.sizeOf(p))
    if (r.put) this.puts(p.name)
    const went = flat(p.at, r.at)
    p.at = r.at
    p.velocity = r.speed
    const fell = -p.velocity[1]
    p.speed = Math.hypot(r.speed[0], r.speed[2])
    if (r.swims || p.swims) wet(this, p, r.swims, r.deep, r.swims && !p.swims ? Math.max(fell, 0) : 0)
    if (r.grounded && !p.grounded && r.speed[1] < -1) this.reach("steps", p.at, 2.5, "player")
    p.grounded = r.grounded
    if (p.grounded) this.tread(p, went, p.sneaks ? 0.12 : p.runs ? 3 : 1)
    if (r.pressed >= 0) this.press(this.slots[r.pressed]!, p)
    if (catchOn(this, i)) return
    if (r.touches >= 0) this.touches.add(`player ${this.slots[r.touches]?.name}`)
    if (p.act && this.s.time >= p.act.begun + p.act.seconds) p.act = null
    if (i.use) {
      p.target = this.aim()
      if (p.target) this.reachFor(p.target)
    }
    if (p.act?.name === "throw") { if (touches(this, p)) this.throw(p.act.thing!) }
    else if (i.throw) {
      // What is in the hand, or else the last thing of the pockets that can be thrown. What is worn stays on.
      const name = [...p.items].reverse().find(n => { const k = this.kindOf(this.thing(n)!); return k.body === "loose" && !k.worn })
      if (name) startAct(this, p, "throw", { thing: name })
    }
  }
  /** The player uses something at once, and their hand goes there. */
  reachFor(name: string): void {
    const p = this.s.player
    const t = this.thing(name)
    const takes = t !== null && !!this.kindOf(t).carry
    startAct(this, p, takes ? "take" : "reach", { to: !t ? this.pointOn(this.person(name)!, 1.15) : takes ? middleOf(this, t) : handle(this, p, t, 1.15), thing: takes ? name : null })
    this.use(p, name)
  }
  /** Shakes the gamepad that the player has in their hands, unless they do not want that. */
  rumble(much: number, seconds: number): void { if (this.s.pad.by !== "keys" && input.primaryPad !== null && input.rumble && much > 0) host.rumble(clamp(much, 0, 1), clamp(seconds, 0, 5)) }
  /** Turns the player's view to where the mouse has it. It comes before all rules, so that a shot goes where the picture shows. */
  look(i: Input): void {
    this.orbitInput = null
    if (hasOrbitInput(this)) {
      // The host adds relative mouse movement to the last player heading it received.
      // Read the difference before steering turns the wearer to walk.
      const delta = (a: number): number => i.by_yaw || Math.abs(a) < 1e-6 ? 0 : a / RADIANS
      this.orbitInput = { right: delta(wrapped(i.yaw - this.s.player.heading)), up: delta(i.pitch - this.s.player.pitch), wheel: i.wheel ?? 0 }
    }
    // Nobody looks around while others direct the camera, and in a view from outside the player turns to where they go.
    if (this.s.cutscene || this.s.talk || (looksOn(this) && !i.by_yaw)) return
    this.s.player.heading = i.yaw
    this.s.player.pitch = clamp(i.pitch, -1.5, 1.5)
  }
  /** Tells the place of the game's own keys, also while a screen lets the world stand still: those that went down, and those that are not down any more. */
  keys(keys: readonly string[], down: readonly string[]): void {
    for (const key of keys) { this.s.keys[key] = this.s.time; this.call(`${this.s.place}.press`, this.def.on?.["press"], { key }) }
    for (const key of Object.keys(this.s.keys)) {
      if (down.includes(key)) continue
      const seconds = this.s.time - this.s.keys[key]!
      delete this.s.keys[key]
      this.call(`${this.s.place}.release`, this.def.on?.["release"], { key, seconds })
    }
  }
  /** Sets a part of the state from outside of the rules, such as "state.fuses" or "safe.open". */
  change(path: string, value: Data): void {
    const at = path.indexOf("."), who = path.slice(0, at), key = path.slice(at + 1), x = this.thing(who) ?? this.person(who)
    const state = who === "state" ? this.s.shared : x && x !== this.s.player ? x.state : null
    const all = [...Object.keys(this.s.shared).map(k => `state.${k}`), ...[...this.s.things, ...this.s.people].flatMap(t => Object.keys(t.state).map(k => `${t.name}.${k}`))]
    if (!state || !(key in state)) throw unknown("part of the state", path, all, { example: `set ${all[0] ?? "state.found"}=${JSON.stringify(all[0] ? 1 : true)}` })
    const was = state[key]
    if (was !== null && value !== null && typeof was !== typeof value) throw new Refusal(`${path} is ${JSON.stringify(was)}, and ${JSON.stringify(value)} is of another kind`, { example: `set ${path}=${JSON.stringify(was)}` })
    state[key] = value
    this.note(who === "state" ? "world.state" : who, key, was, value)
  }
  /** What `put` was given as a relation: a name of a spot, of a thing, or a point. */
  relation(where: unknown): Record<string, unknown> {
    if (typeof where === "string") return this.thing(where) || this.person(where) ? { next_to: where } : { at: where }
    return Array.isArray(where) ? { at: where } : where as Record<string, unknown>
  }
  /** Where someone goes who is put somewhere. At a thing they stand where they can use it. */
  resting(p: PersonState, where: unknown): ReturnType<Level["resolve"]> {
    const front = typeof where === "string" && this.thing(where) ? this.map.before(where) : null
    if (front) try { return this.map.resolve(p.name, p.kind, { at: front }) } catch (e) { if (!(e instanceof Refusal)) throw e }
    return this.map.resolve(p.name, p.kind, this.relation(where))
  }
  /** Footsteps, which come with the meters. */
  tread(p: PersonState, meters: number, loud: number): void {
    p.stride += meters
    const step = 0.45 + p.speed * 0.17
    if (p.stride < step) return
    p.stride -= step
    this.reach("steps", p.at, loud, p.name)
  }
  use(who: PersonState, name: string): void {
    const t = this.thing(name)
    const x = t ?? this.person(name)
    if (!x) return
    this.tale(`${who.name} uses ${x.name}`)
    this.tell(x, "use", { by: this.faceOf(who.name) })
    if (t && this.kindOf(t).carry && !t.holder && !t.gone) this.take(who, t)
    else if (t && isVehicle(this, t) && !this.rule(t, "use")) getIn(this, who, t)
    else if (t && this.kindOf(t).climb && !this.rule(t, "use")) climbOnto(this, who, t)
  }
  private throw(name: string): void {
    const p = this.s.player
    const t = this.thing(name)!
    if (t.holder !== p.name) return
    const look = ahead(p.heading, p.pitch)
    this.letGo(t)
    this.place(t, add(this.eyes(p), scale(look, 0.55)), byHeading(p.heading))
    host.push(this.number(t), add(scale(look, this.hands.throws), [0, 1.2, 0]))
  }

  // --- Time

  touches = new Set<string>()

  /** Tells the engine who has what in their hands. */
  private fillHands(): void { for (const p of [this.s.player, ...this.s.people]) for (const name of p.items) host.hold(this.numberOf(name), p === this.s.player ? 1 : p.slot + 2) }
  /** Begins: `start` rules, and the first poses. */
  begin(): void {
    this.allPlaced()
    host.stand(this.s.player.at, true)
    this.fillHands()
    beginCamera(this)
    for (const p of [...this.s.people]) { const put = p.spawned ? undefined : this.def.things[p.name]; if (put) bring(this, p, itemsOf(put)) }
    for (const t of this.s.things) if (t.cloth && !t.gone) lay(this, t)
    this.call(`${this.s.place}.start`, this.def.on?.["start"], {})
    for (const p of this.s.people) if (p.route.spots.length && p.task.name === "none") p.task = { ...resting(0), name: "patrol", step: 0 }
    for (const x of [...this.s.things, ...this.s.people]) if (!x.spawned && this.isThere(x) && !("home" in x && x.gone)) this.tell(x, "start")
    for (const t of this.s.things) this.pose(t)
    this.attachments(true)
    lampsOff(this)
    this.tellEffects()
    tellGrips(this, true)
  }

  /** Whether the host needs to load a place or resume a snapshot. */
  leaves(): boolean { return this.s.next !== null && !this.s.next.anew }
  /** Begins the place anew when a rule asked for that. */
  restarts(): boolean {
    if (!this.s.next?.anew) return false
    this.setModal(null)
    this.s = this.fresh()
    this.name()
    this.heard = []
    this.story.clear()
    this.begin()
    this.show()
    return true
  }

  private setModal(name: string | null): void {
    const old = this.s.screens.modal
    if (old === name) return
    input.capture(null)
    this.s.screens = { ...NO_SCREENS, modal: name, paused: name !== null }
    if (old !== null) this.call(`${old}.close`, this.files.screens.get(old)?.close, {})
    if (name !== null) this.call(`${name}.open`, this.files.screens.get(name)?.open, {})
  }

  /** Restore only between ticks, after the last rule has returned. */
  finishTick(): boolean {
    if (this.deferred.length) {
      const work = this.deferred
      this.deferred = []
      for (const run of work) this.call("atEnd", run, {})
    }
    const next = this.pending
    if (!next) return false
    this.pending = null
    this.setModal(null)
    const place = next.kept.state.place
    if (!this.bringBack || place !== this.s.place) { this.s.next = { place, snapshot: next.text }; return false }
    this.bringBack(next.kept)
    return true
  }
  /** Takes over another state of the same place. */
  goOnAs(s: WorldState): void {
    this.s = s
    this.name()
    this.story.clear()
  }

  /** Lets those who ride in something get out that is not there any more, as after a change of the files. */
  afoot(): void { for (const p of [this.s.player, ...this.s.people]) if (isLost(this, p)) { p.rides = null; p.stance = null; p.posture = "stands" } }

  /** Run cues before a gesture can end, in the frame that sends its pose and wardrobe. */
  private clothCues(p: PersonState): void {
    const act = p.act
    if (!act?.cloth?.length) return
    try { moveCloth(this, p, act.cloth, act.begun) }
    catch (e) { this.fail(`${p.name}.act(${act.name})`, e); delete act.cloth }
  }

  /** One moment of the world. */
  step(given: Input): void {
    const s = this.s
    const i = { ...given, dt: given.dt * paceOf(this) }
    s.dt = i.dt
    if (given.skip) { if (s.cutscene) s.cutscene.skipping = true; else nextLine(this) }
    this.costs.ticks++
    this.touches.clear()
    this.clothCues(s.player)
    this.play(i)
    for (const p of s.people) {
      if (!this.isThere(p)) continue
      this.clothCues(p)
      // A task that can't go on ends, so that the time of the world goes on.
      try { if (p.rides || !listens(this, p, i.dt)) moveOn(this, p, i.dt); if (!p.rides) slide(p, i.dt); wade(this, p, i.dt) } catch (e) { this.fail(`${p.kind}, task ${p.task.name}`, e); p.task = resting(s.time); p.pushed = [0, 0, 0] }
    }
    this.show()
    for (const k of host.step(i.dt)) {
      const t = this.slots[k.thing]
      if (!t) continue
      const met = k.who >= 0 ? this.roles[k.who] : k.other >= 0 ? this.slots[k.other] : undefined
      this.emit("knock", k.at, { loud: clamp(k.speed / 4, 0.05, 2) }, t.name)
      this.tell(t, "hit", { speed: k.speed, at: k.at, normal: k.normal, part: null, other: met ? this.shapeOf(met) : null })
      if (met && k.who >= 0) this.tell(met, "hit", { speed: k.speed, at: k.at, normal: k.normal, part: k.at[1] > this.eyes(met as PersonState)[1] - 0.15 ? "head" : "body", other: this.shapeOf(t) })
    }
    for (const m of host.moved()) { const t = this.slots[m.thing]; if (t) { t.at = m.at; t.turn = m.turn; t.home = { at: m.at, turn: m.turn } } }
    seeCloths(this)
    drive(this, i.dt)
    fly(this, i.dt)
    this.meet()
    this.roam()
    if (s.tick % EVERY.light === 0) s.player.lit = lightness(host.light(add(s.player.at, [0, s.player.height * 0.7, 0]), s.player.heading))
    if (s.tick % EVERY.target === 0) s.player.target = this.aim()
    s.people.forEach((p, k) => { if ((s.tick + k) % EVERY.sight === 0) this.watch(p, i.dt * EVERY.sight) })
    this.listen()
    s.people.forEach((p, k) => { if ((s.tick + k) % EVERY.loops === 0) this.notice(p) })
    s.time += i.dt
    s.tick++
    expire(this)
    if (s.timers.length) {
      const due = s.timers.filter(t => t.at <= s.time).sort((a, b) => a.at - b.at)
      if (due.length) {
        s.timers = s.timers.filter(t => t.at > s.time)
        for (const t of due) { const x = this.thing(t.who) ?? this.person(t.who); if (x) this.send(x, t.event) }
      }
    }
    for (const p of [s.player, ...s.people]) if (p.saying && p.saying.until <= s.time) p.saying = null
    this.call(`${s.place}.tick`, this.def.on?.["tick"], {})
    for (const t of s.things) if (!t.gone) this.tell(t, "tick")
    for (const p of s.people) this.tell(p, "tick")
    for (const { thing, model } of this.flowing.splice(0)) if (thing.showed[model]?.[0] !== s.tick) this.spread(thing, NO_COPIES, model)
    for (const t of s.things) this.pose(t)
    this.attachments()
    if (!s.player.rides && !s.player.climbs) {
      const { at, turned: spin } = host.carry(i.dt)
      if (!isBodiless(this)) s.player.at = at
      if (spin) s.player.heading = wrapped(s.player.heading + spin)
    }
    this.tellEffects()
    if (s.cutscene) roll(this)
    this.judge()
    this.film(given.dt)
    tellGrips(this)
  }
  /** Moves the camera on by some seconds of whoever plays. */
  film(seconds: number): void {
    this.filming = filmed(this) ?? overheard(this)
    direct(this, seconds)
    this.was_put.clear()
  }
  /** Looks whether the goal of the place is reached. A cutscene goes on to its end first. */
  judge(): void {
    if (this.def.goal && !this.s.cutscene && this.s.stage === "play" && this.call(`${this.s.place}.goal`, this.def.goal, {}) === true) this.end("won", this.s.ending)
  }

  /** The loose things of this tick by the square of the floor that they are on, for those who walk around them. */
  private squares = new Map<number, ThingState[]>()
  private squared = -1
  /** The loose things that can be within `SQUARE` meters of a point. */
  looseNear(at: V3): ThingState[] {
    const square = (x: number, z: number): number => Math.floor(x / SQUARE) * 100003 + Math.floor(z / SQUARE)
    if (this.squared !== this.s.tick) {
      this.squared = this.s.tick
      this.squares.clear()
      for (const t of this.s.things) {
        if (t.gone || t.holder || this.kindOf(t).body !== "loose" || isVehicle(this, t)) continue
        const n = square(t.at[0], t.at[2]), there = this.squares.get(n)
        if (there) there.push(t); else this.squares.set(n, [t])
      }
    }
    const out: ThingState[] = []
    if (!this.squares.size) return out
    for (const x of [-SQUARE, 0, SQUARE]) for (const z of [-SQUARE, 0, SQUARE]) { const there = this.squares.get(square(at[0] + x, at[2] + z)); if (there) out.push(...there) }
    return out.filter(t => !t.gone && !t.holder)
  }

  /** Whether someone stands on or in a thing. */
  private isInside(p: PersonState, t: ThingState): boolean {
    const [w, h, d] = this.map.sizeOf(t.model), middle = middleOf(this, t)
    if (flat(p.at, middle) > Math.hypot(w, h, d) / 2 + FEET) return false
    // The nearest point of the thing's box to someone, whose body goes from the feet up.
    const back: Q4 = [-t.turn[0], -t.turn[1], -t.turn[2], t.turn[3]], tall = p.posture === "stands" ? this.built(p).height - 0.1 : 1
    return [0.05, 0.5, 1].some(k => { const [x, y, z] = turned(back, sub(add(p.at, [0, tall * k, 0]), middle)); return Math.abs(x) < w / 2 + FEET && Math.abs(y) < h / 2 + tall / 4 && Math.abs(z) < d / 2 + FEET })
  }
  /** Tells rules of those who begin to touch. */
  private meet(): void {
    const all: PersonState[] = [...(isBodiless(this) ? [] : [this.s.player]), ...this.s.people].filter(p => !p.rides)
    for (let i = 0; i < all.length; i++) for (let k = i + 1; k < all.length; k++) if (Math.abs(all[i]!.at[1] - all[k]!.at[1]) < 1.5 && flat(all[i]!.at, all[k]!.at) < TOUCH) this.touches.add(`${all[i]!.name} ${all[k]!.name}`)
    // Nobody runs into what is thin, so whoever stands in it touches it.
    for (const t of this.s.things) if (!t.gone && t.shown && !t.holder && this.kindOf(t).body === "thin" && this.rule(t, "touch")) for (const p of all) if (this.isInside(p, t)) this.touches.add(`${p.name} ${t.name}`)
    const before = this.s.touching
    this.s.touching = [...this.touches].sort()
    for (const pair of this.s.touching) {
      if (before.includes(pair) || pair.endsWith(" crush")) continue
      const [a, b] = pair.split(" ").map(n => this.person(n) ?? this.thing(n))
      if (!a || !b) continue
      if (this.person(a.name) && this.person(b.name)) this.tale(`${a.name} and ${b.name} touch`)
      this.tell(a, "touch", { by: this.faceOf(b.name) })
      this.tell(b, "touch", { by: this.faceOf(a.name) })
    }
  }
  /** Tells the place of those who go from area to area. */
  private roam(): void {
    if (this.s.tick % 6) return
    for (const p of [...(isBodiless(this) ? [] : [this.s.player]), ...this.s.people]) {
      const now = this.map.areaOf(p.at) ?? ""
      const was = this.s.inside[p.name] ?? ""
      if (now === was) continue
      this.s.inside[p.name] = now
      if (was) this.call(`${this.s.place}.leave`, this.def.on?.["leave"], { who: this.faceOf(p.name), area: was })
      if (now && p === this.s.player) this.tale("the player is in", `the player is in ${now}`)
      if (now) this.call(`${this.s.place}.enter`, this.def.on?.["enter"], { who: this.faceOf(p.name), area: now })
    }
  }

  /** Tells the engine where everyone is and what they do. Those who do not lie are solid to the player and to things that roll. */
  show(): void {
    let last = -1
    this.s.people.forEach(p => {
      last = Math.max(last, p.slot)
      if (!this.isThere(p)) return
      if (p.rides) return
      const doing = p.posture === "lies" ? DOING.lie : p.posture === "sits" ? DOING.sit : p.act?.name === "phone" ? DOING.phone : p.saying || speaks(this, p.name) ? DOING.talk : DOING.stand
      const seat = p.seat ? this.thing(p.seat) : null
      host.person(p.slot, p.at, p.heading, p.speed, p.side, p.sneaks, doing, seat ? needSeat(this.files, seat.kind, this.kindOf(seat), seat.model)[1] : 0, this.tall(p), p.looks, this.placed.has(p.name))
    })
    // The engine hides those whom it hears nothing of, up to the last number that it hears of.
    const spare = Math.max(-1, ...Object.values(this.spares.people).flat())
    if (last < spare) host.away(spare)
    showAims(this)
    const names: string[] = []
    const numbers: number[] = []
    for (const p of [this.s.player, ...this.s.people]) {
      if (p !== this.s.player && !this.isThere(p)) continue
      if (!p.act && reloads(this, p)) {
        names.push("reload")
        numbers.push(p === this.s.player ? 1 : p.slot + 2, this.s.time - p.reload!.begun, p.reload!.seconds, 0, -1, 0, 0, 0, 0)
      }
      showStance(this, p, p === this.s.player ? 1 : p.slot + 2, names, numbers)
      if (!p.act) continue
      const to = p.act.push ?? pointOf(this, p.act)
      names.push(p.act.name)
      numbers.push(p === this.s.player ? 1 : p.slot + 2, this.s.time - p.act.begun, p.act.seconds, p.act.touch, p.act.thing ? this.numberOf(p.act.thing) : -1, to ? 1 : 0, ...(to ?? [0, 0, 0]))
    }
    host.acts(names, numbers)
    for (const p of [this.s.player, ...this.s.people]) {
      if (!canWear(this.wardrobes[p.kind]) || (p !== this.s.player && !this.isThere(p))) continue
      const who = p === this.s.player ? 1 : p.slot + 2, worn = p.clothes?.worn ?? [], now = JSON.stringify(worn)
      if (this.dressed.get(who) === now) continue
      this.dressed.set(who, now)
      host.wears(who, worn.map(({ fastened, thing, ...x }) => (thing === undefined ? { ...x, closed: Object.values(fastenedIn({ garment: x.garment, figure: "" }, this.files.garments, fastened)) } : { ...x, thing: this.numberOf(thing) })))
    }
    host.loops(this.s.loops.map(keyOf), this.s.loops.flatMap(l => [...this.placeOf(l), l.loud, l.speech ? 1 : 0, l.pitch ?? 1, l.who !== null && this.placed.has(l.who) ? 1 : 0]))
    this.placed.clear()
  }
}

const size3 = (a: V3): number => Math.hypot(a[0], a[1], a[2])
/** From 0 for the dark at half a lux to 1 for a lit room with 100. Eyes count in steps of ten. */
export const lightness = (lux: number): number => clamp((Math.log10(Math.max(lux, 1e-4)) + 0.3) / 2.3, 0, 1)
/** What a thing is for the engine, as `host.body` has it. */
const bodyFor = ({ body = "still" }: KindDef, t: ThingState): 0 | 1 | 2 | 3 => (t.gone || t.holder || !t.shown ? 0 : t.stuck ? 3 : body === "still" ? 1 : body === "loose" ? 2 : 3)
/** A name as someone would read it. */
export const words = (name: string): string => name.replace(/_/g, " ")

/** One look that does what two do after each other. A time of day by its name leaves only the lamps as they were. */
function bothLooks(first: Record<string, unknown>, then: Record<string, unknown>): Record<string, unknown> {
  if ("from" in then) return { ...Object.fromEntries(["lamps", "warmth", "outside", "outside_loud"].flatMap(k => (k in first ? [[k, first[k]]] : []))), ...then }
  return { ...first, ...then, ...("sun" in first || "sun" in then ? { sun: { ...first["sun"] as object, ...then["sun"] as object } } : {}) }
}

function nearestSpot(w: World, p: PersonState): number {
  let best = 0
  p.route.spots.forEach((s, i) => { if (flat(w.point(s), p.at) < flat(w.point(p.route.spots[best]!), p.at)) best = i })
  return best
}

/** How a rule makes a sound. */
interface Loud { loud?: number; only_player?: boolean; on?: boolean; speech?: boolean }
const headingOfWay = (way: V3): number => headingTo([0, 0, 0], way)
type Pace = { run?: boolean; sneak?: boolean }
const pace = (how?: Pace): { run: boolean; sneak: boolean } => ({ run: how?.run ?? false, sneak: how?.sneak ?? false })

export function inWords(x: unknown): string {
  if (typeof x === "string") return x
  if (x instanceof Held) return x.inWords()
  if (x && typeof x === "object" && STATE in x) { const s = (x as any)[STATE]; return `${s.name}${JSON.stringify(s.state)}` }
  if (typeof x === "number") return String(Math.round(x * 1000) / 1000)
  if (Array.isArray(x)) return `[${x.map(inWords).join(", ")}]`
  return JSON.stringify(x) ?? String(x)
}

/** Functions that take numbers of any sort. */
const ANYTHING = new Set(["log", "pick"])
/** Getters and functions for the objects that rules get. Both get the object first. */
function props(get: Record<string, (o: any) => unknown>, call: Record<string, (o: any, ...more: any[]) => unknown>): PropertyDescriptorMap {
  const out: PropertyDescriptorMap = {}
  for (const [k, f] of Object.entries(get)) out[k] = { get() { return f(this) }, enumerable: false }
  for (const [k, f] of Object.entries(call)) out[k] = {
    value(...more: unknown[]) {
      if (!ANYTHING.has(k)) for (const x of more) { const odd = noNumber(x); if (odd) throw notNumber(`${k} gets`, odd) }
      return f(this, ...more)
    },
  }
  return out
}
