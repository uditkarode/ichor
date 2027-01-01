/**
 * What the engine does for the scripts. Each function is one question to the program, by its name, with a text and
 * numbers. Places are in meters, headings in radians clockwise from north, and turns are quaternions x, y, z, w.
 */
import type { Data } from "ichor"
import { Refusal } from "./refusal.js"
import type { Sight } from "./ui.js"

export type V3 = [number, number, number]
export type Q4 = [number, number, number, number]

/** Storage and network messages share the game API’s plain JSON data type. */
export function encodeData(value: Data, use: "storage" | "multiplayer"): string {
  try {
    return JSON.stringify(value, (_, x: unknown) => {
      if (x === null || typeof x === "string" || typeof x === "boolean" || Number.isFinite(x) || Array.isArray(x) ||
          (typeof x === "object" && (Object.getPrototypeOf(x) === Object.prototype || Object.getPrototypeOf(x) === null))) return x
      throw new Refusal(`${use} needs plain JSON data with finite numbers`)
    })
  } catch (error) {
    if (error instanceof Refusal) throw error
    throw new Refusal(`${use} needs plain JSON data without cycles`)
  }
}

type Answer = number[] | string | ArrayBuffer
const engine = (globalThis as unknown as { ask: (what: string, text?: string, ...given: [] | [readonly number[]] | ArrayBuffer[]) => Answer }).ask
/** A number that is none, as after a calculation with something that is missing, is refused here, where the trace still leads to it. */
function ask(what: string, text = "", given: readonly number[] = []): Answer {
  // The sum is a number when all of them are.
  let sum = 0
  for (let i = 0; i < given.length; i++) sum += given[i]!
  if (!Number.isFinite(sum)) for (const n of given) if (typeof n === "number" && !Number.isFinite(n)) throw new Refusal(`a place, a speed or an angle is ${n} here (in the question "${what}"): something in the calculation before it is missing`)
  return engine(what, text, given)
}
/** Tells the engine that a call that goes on for long is not stuck. Returns the seconds that the processor worked so far. */
export const breathe = (globalThis as unknown as { breathe: () => number }).breathe

const numbers = (what: string, text?: string, given?: readonly number[]): number[] => ask(what, text, given) as number[]

/** A box that may be turned around its middle: middle, half sizes, heading. */
export interface Block { at: V3; half: V3; turn: number }

/** In the order of `Seen` in pkg/game/marks.blood. */
const SEEN: readonly Sight["seen"][] = ["shows", "at the edge", "behind a wall", "out of view", "gone"]

export const host = {
  // --- Questions about the world

  /** The size of a model and where its middle is beside its origin, or nothing when there is no such model. */
  size(model: string): { size: V3; middle: V3 } | null {
    const n = numbers("size", model)
    return n.length ? { size: [n[0]!, n[1]!, n[2]!], middle: [n[3]!, n[4]!, n[5]!] } : null
  },
  /** The height of the scenery's first surface below a point. */
  floor(at: V3): number | null { return numbers("floor", "", at)[0] ?? null },
  /** The same, where loose and placed things count too. */
  top(at: V3): number | null { return numbers("top", "", at)[0] ?? null },
  /** The height of the ground where a body can stand, or nothing. */
  open(x: number, z: number): number | null { return numbers("open", "", [x, z])[0] ?? null },
  /** The corners of a way that a body can walk, the end included, or nothing when there is none. */
  way(from: V3, to: V3): V3[] | null {
    const n = numbers("way", "", [from[0], from[1], from[2], to[0], to[1], to[2]])
    if (!n.length) return null
    const out: V3[] = []
    for (let i = 0; i < n.length; i += 3) out.push([n[i]!, n[i + 1]!, n[i + 2]!])
    return out
  },
  /** The first solid thing on a straight way: how far it is, and the thing's number or -1 for the scenery. */
  ray(from: V3, to: V3, past = -1): { share: number; thing: number } | null {
    const n = numbers("ray", "", [from[0], from[1], from[2], to[0], to[1], to[2], past])
    return n.length ? { share: n[0]!, thing: n[1]! } : null
  },
  /** Hands the land of a place over, before the place is there. `landAt` is about the last one. */
  land(land: object): void { ask("land", JSON.stringify(land)) },
  /** The height of the land, that of the water there or nothing, the meters to the shore of that, below 0 in the water, and the place of the shape in the land that it belongs to. */
  landAt(x: number, z: number): { y: number; water: number | null; shore: number; whose: number | null } {
    const n = numbers("land_at", "", [x, z])
    return { y: n[0] ?? 0, water: n[1] === undefined || n[1] < -1e5 ? null : n[1], shore: n[2] ?? 1e6, whose: (n[3] ?? -1) < 0 ? null : n[3]! }
  },
  /** The cells that the engine walks on: how many there are on each side, how wide each one is, and the corner in the north west. */
  cells(): { side: number; wide: number; x: number; z: number } { const n = numbers("cells"); return { side: n[0]!, wide: n[1]!, x: n[2]!, z: n[3]! } },
  /** The same with the way out of what it meets, and the number of what that is made of, as in `Stuff` of pkg/sound. */
  strike(from: V3, to: V3, past = -1): { share: number; thing: number; normal: V3; kind: number } | null {
    const n = numbers("strike", "", [from[0], from[1], from[2], to[0], to[1], to[2], past])
    return n.length ? { share: n[0]!, thing: n[1]!, normal: [n[2]!, n[3]!, n[4]!], kind: n[5]! } : null
  },
  /** Where the camera is that looks along `yaw` and `pitch` from behind the player's shoulder. */
  camera(yaw: number, pitch: number, shoulder: V3): V3 { return numbers("camera", "", [yaw, pitch, ...shoulder]) as V3 },
  /** What is in the way of a box: the numbers of things, and -1 for the scenery. */
  overlaps(b: Block, past = -1): number[] { return numbers("overlaps", "", [b.at[0], b.at[1], b.at[2], b.half[0], b.half[1], b.half[2], b.turn, past]) },
  /** Lux at a point, from the sky and all lamps that reach it. */
  light(at: V3, heading: number): number { return numbers("light", "", [at[0], at[1], at[2], heading])[0]! },
  /** The decibels, dB(A), of the wind, the rain, the water and what else goes on outside, as much of it as comes to a point. */
  noise(at: V3): number { return numbers("noise", "", at)[0]! },

  // --- Things. They are numbered in the order that the place has them in.

  /** Puts a thing somewhere at once. */
  /** Moves a thing to a place, with what is in its way. One that is `placed` is there at once, and did not go there. */
  put(thing: number, at: V3, turn: Q4, placed = false): void { ask("put", "", [thing, at[0], at[1], at[2], turn[0], turn[1], turn[2], turn[3], placed ? 1 : 0]) },
  /** 0: gone. 1: solid and still. 2: loose. 3: drawn, but not solid. */
  body(thing: number, as: 0 | 1 | 2 | 3): void { ask("body", "", [thing, as]) },
  /** Another model for a thing. Tells whether it is one that the thing can have. */
  model(thing: number, model: string): boolean { return numbers("model", model, [thing]).length > 0 },
  /** Shows the clips of a thing's model as they are after some seconds. Tells whether it has any. */
  play(thing: number, seconds: number): boolean { return numbers("play", "", [thing, seconds]).length > 0 },
  /** Where a thing is, for loose ones, and how fast. */
  where(thing: number): { at: V3; turn: Q4; speed: V3 } {
    const n = numbers("where", "", [thing])
    return { at: [n[0]!, n[1]!, n[2]!], turn: [n[3]!, n[4]!, n[5]!, n[6]!], speed: [n[7]!, n[8]!, n[9]!] }
  },
  /** The number of what a thing is made of, as in `strike`. */
  madeOf(thing: number): number { return numbers("made_of", "", [thing])[0]! },
  /** Who has a thing in their hands: 0 for nobody, 1 for the player, and 2 for the first of the characters. */
  hold(thing: number, who: number): void { ask("hold", "", [thing, who]) },
  push(thing: number, speed: V3): void { ask("push", "", [thing, ...speed]) },
  /** Moves all loose things on. Returns what struck something: thing, speed, place, and the other thing or the character that it
   * struck, or -1, and the way out of that. */
  step(seconds: number): { thing: number; speed: number; at: V3; other: number; who: number; normal: V3 }[] {
    const n = numbers("step", "", [seconds])
    const out = []
    for (let i = 0; i < n.length; i += 10) out.push({ thing: n[i]!, speed: n[i + 1]!, at: [n[i + 2]!, n[i + 3]!, n[i + 4]!] as V3, other: n[i + 5]!, who: n[i + 6]!, normal: [n[i + 7]!, n[i + 8]!, n[i + 9]!] as V3 })
    return out
  },

  /** The loose things that moved in the last step, and how they lie. */
  moved(): { thing: number; at: V3; turn: Q4 }[] {
    const n = numbers("moved")
    const out = []
    for (let i = 0; i < n.length; i += 8) out.push({ thing: n[i]!, at: [n[i + 1]!, n[i + 2]!, n[i + 3]!] as V3, turn: [n[i + 4]!, n[i + 5]!, n[i + 6]!, n[i + 7]!] as Q4 })
    return out
  },
  /** Puts all loose things of the scene back to where they were when the place was loaded. */
  reset(): void { ask("reset") },

  // --- The player's body

  stand(at: V3, placed = false): void { ask("stand", "", [...at, placed ? 1 : 0]) },
  /** Walks for a moment towards a speed over the ground, and jumps. `eyes` is how high these are, and `size` how large they are beside someone who is 1.8 m tall. Returns the feet, the
   * speed, whether they are on the ground, and the thing that they stand against, or -1. `pressed` is the thing
   * that moves and presses them against something, or -1. Whoever fell out of the world was `put` back to where they stood. */
  walk(speedX: number, speedZ: number, jump: number, eyes: number, seconds: number, dives: boolean, sneaks: boolean, size: number): { at: V3; speed: V3; grounded: boolean; touches: number; pressed: number; swims: boolean; deep: number; put: boolean } {
    const n = numbers("walk", "", [speedX, speedZ, jump, eyes, seconds, dives ? 1 : 0, sneaks ? 1 : 0, size])
    return { at: [n[0]!, n[1]!, n[2]!], speed: [n[3]!, n[4]!, n[5]!], grounded: n[6] !== 0, touches: n[7]!, pressed: n[8]!, swims: n[9] !== 0, deep: n[10]!, put: n[11] !== 0 }
  },
  /** Whether there is water in the place, and the height of its surface at a point, or null where there is none. */
  wet(): boolean { return numbers("wet")[0] === 1 },
  water(x: number, z: number): number | null { return numbers("water", "", [x, z])[0] ?? null },
  /** Takes the player along with what they stand on, after that moved. Returns the feet, and the radians clockwise that it turned them. */
  carry(seconds: number): { at: V3; turned: number } { const n = numbers("carry", "", [seconds]); return { at: [n[0]!, n[1]!, n[2]!], turned: n[3]! } },

  /** Changes the speed of the player at once. */
  shove(speed: V3): void { ask("shove", "", speed) },

  // --- What is shown and heard. In a test only the bodies of characters count.

  /** Where a character is and what they do: `ahead` and `side` are their speed along the heading and to the right of it, `doing`
   * is one of DOING, `seat` the height of what they sit on, `eyes` how high their eyes are above `at`, and `looks` the point that their eyes are on. Those who are `placed` were put there
   * and did not go there. */
  person(who: number, at: V3, heading: number, ahead: number, side: number, low: boolean, doing: number, seat: number, eyes: number, looks: V3 | null, placed = false): void {
    const given = [who, at[0], at[1], at[2], heading, ahead, side, low ? 1 : 0, doing, seat, placed ? 1 : 0, eyes]
    if (looks) given.push(looks[0], looks[1], looks[2])
    ask("person", "", given)
  },
  /** Hides a character, and tells how many there are up to them. */
  away(who: number): void { ask("away", "", [who]) },
  /** The name of a character that was spawned, for who looks at the game from outside. */
  named(who: number, name: string): void { ask("named", name, [who]) },
  /** All who aim with something now. For each there are nineteen numbers: who as for `hold`, the thing, where it is and its turn,
   * the places of the right and the left hand, which part of the way up it has come, and their eyes. */
  aims(list: number[]): void { engine("aims", "", list) },
  /** All that people do with their hands or their whole body now, by the names in moves.ts. For each there are nine numbers: who
   * as for `hold`, seconds since it began, its seconds, the moment of the touch, the thing or -1, and whether there is a point
   * that it is about, with that point. */
  acts(names: string[], list: number[]): void { engine("acts", names.join(" "), list) },
  /** What someone wears from now on, from the skin outwards. `who` is as for `hold`. */
  wears(who: number, clothes: object[]): void { ask("wears", JSON.stringify(clothes), [who]) },
  look(look: object): void { ask("look", JSON.stringify(look)) },
  /** The PNG files in assets/, in the order that `paint` counts them in. */
  pictures(): { name: string; width: number; height: number }[] { return JSON.parse(ask("pictures") as string) },
  /** How wide the letters of the game's own fonts are, as JSON for each language, or an empty text. */
  letters(): string { return ask("letters") as string },
  /** Where marks are in a picture of this size, which looks along `yaw` and `pitch` from the player's eyes or from behind
   * their shoulder. A mark is given by the numbers that `paint` has for it. */
  sights(width: number, height: number, yaw: number, pitch: number, shoulder: V3 | null, marks: number[][]): Sight[] {
    const n = numbers("sights", "", [width, height, yaw, pitch, shoulder ? 1 : 0, ...(shoulder ?? [0, 0, 0]), ...marks.flat()])
    return marks.map((_, i) => ({ seen: SEEN[n[i * 4]!]!, x: n[i * 4 + 1]!, y: n[i * 4 + 2]!, turn: n[i * 4 + 3]! }))
  },
  /** Where the camera is and what its lens is like, in the order of `Film.of` in pkg/game/film.blood. */
  film(numbers: number[]): void { engine("film", "", numbers) },
  /** Radians that the camera of the scene takes in from top to bottom. */
  lens(): number { return numbers("lens")[0]! },
  /** A picture over the picture: see ui.ts. */
  paint(list: number[]): void { engine("paint", "", list) },
  sound(name: string, at: V3, loud: number, speech: boolean): void { ask("sound", name, [...at, loud, speech ? 1 : 0]) },
  /** All sounds that go on now. A key is the name of the sound, a colon, and what tells it from others. For each there are its place,
   * how loud it is, 1 for speech, and how high it is. */
  loops(keys: string[], list: number[]): void { engine("loops", keys.join(" "), list) },
  /** Changes the music within some seconds. Without a name it ends. */
  music(name: string | null, loud: number, seconds: number): void { ask("music", name ?? "", [loud, seconds]) },
  /** Whether the mouse is free, for screens with buttons. */
  mouse(free: boolean): void { ask("mouse", "", [free ? 1 : 0]) },
  /** What the driver of a thing does: gas and steering from -1 to 1, and the hand brake from 0 to 1. */
  drive(thing: number, gas: number, side: number, brake: number): void { ask("drive", "", [thing, gas, side, brake]) },
  /** Meters a second along the front of something that drives, those that its tires slide, and the gas that it has. */
  drivesAt(thing: number): { speed: number; slides: number; gas: number } { const n = numbers("drives_at", "", [thing]); return { speed: n[0]!, slides: n[1]!, gas: n[2]! } },
  /** Puts the player's body into a thing, or takes it out: the top of the seat, the heading of the thing, the eyes above the seat, and where the camera is behind and above them. */
  ride(r: { thing: number; at: V3; heading: number; eyes: number; back: number; up: number; placed?: boolean } | null): void { if (r) ask("ride", "", [r.thing, ...r.at, r.heading, r.eyes, r.back, r.up, r.placed ? 1 : 0]); else ask("ride") },
  /** Copies of a model that a thing shows from now on, in place of those of the same model that it showed before. The bytes are
   * those of `Copies` in script/kernels/ichor.rs. */
  appearance(thing: number, data: number[]): void { ask("appearance", "", [thing, ...data]) },
  deform(model: string, vertices: ArrayBuffer): void { engine("deform", model, vertices) },
  copies(thing: number, model: string, copies: ArrayBuffer): void { engine("copies", `${thing} ${model}`, copies) },
  // --- Cloth. `put` lays it down flat again.

  /** The fabric and the color of a cloth, and how far each of its fastenings is closed. Tells whether there are such. */
  dress(thing: number, fabric: string, color: string, closed: readonly number[]): boolean { return numbers("dress", `${fabric} ${color}`, [thing, ...closed]).length > 0 },
  clothAt(thing: number, place: string, part: readonly number[]): V3 | null {
    const n = numbers("cloth_at", place, [thing, ...part])
    return n.length ? [n[0]!, n[1]!, n[2]!] : null
  },
  heldShape(thing: number): number[] { return numbers("held_shape", "", [thing]) },
  resumeShape(thing: number, xyz: number[]): void { numbers("resume_shape", "", [thing, ...xyz]) },
  /** All that holds cloth, as JSON: see `Held` in pkg/game/cloths.blood. */
  grips(all: string): void { ask("grips", all) },
  /** The numbers of those that something pulled the cloth out of since the last time. */
  slips(): number[] { return numbers("slips") },
  /** Whether there is a picture that measures the grips, and for each that it has measured by its number whether it holds, and how many meters are left
   * between what holds it and its place on the cloth. */
  holds(): { measures: boolean; all: Map<number, { holds: boolean; off: number }> } {
    const n = numbers("holds"), all = new Map<number, { holds: boolean; off: number }>()
    for (let i = 1; i < n.length; i += 3) all.set(n[i]!, { holds: n[i + 1] !== 0, off: n[i + 2]! })
    return { measures: n[0] === 1, all }
  },
  /** The pieces of a garment that is a thing that are not where they belong on someone, or nothing while no picture has told where both are. */
  piecesOff(thing: number, who: number): { piece: string; cm: number }[] | null { return JSON.parse(ask("pieces_off", "", [thing, who]) as string) },
  /** How much of each fastening of a cloth is closed in the picture, by the number of its thing. */
  shut(): Map<number, number[]> {
    const n = numbers("shut"), all = new Map<number, number[]>()
    for (let i = 0; i < n.length; i += 2 + n[i + 1]!) all.set(n[i]!, n.slice(i + 2, i + 2 + n[i + 1]!))
    return all
  },
  /** The middle of each cloth as it is now, and whether it lies still. */
  cloths(): { thing: number; at: V3; rests: boolean }[] {
    const n = numbers("cloths"), out = []
    for (let i = 0; i < n.length; i += 5) out.push({ thing: n[i]!, at: [n[i + 1]!, n[i + 2]!, n[i + 3]!] as V3, rests: n[i + 4] !== 0 })
    return out
  },
  /** The first cloth on a straight way, the way out of it, and the point of the cloth there: from 0 to 1 across it and along its warp. */
  clothRay(from: V3, to: V3): { share: number; thing: number; normal: V3; part: [number, number] } | null {
    const n = numbers("cloth_ray", "", [...from, ...to])
    return n.length ? { share: n[0]!, thing: n[1]!, normal: [n[2]!, n[3]!, n[4]!], part: [n[5]!, n[6]!] } : null
  },
  /** All effects that there are, in place of those of the last time. `time` is that of the world, and `thing` a number or null. */
  effects(time: number, all: object[]): void { ask("effects", JSON.stringify({ time, all })) },
  log(text: string): void { ask("log", text) },

  // --- The player at the computer. The engine's side is in pkg/game/player.blood.

  /** Live device configuration. The caller decides what to persist. */
  devices(all: object): void { ask("devices", JSON.stringify(all)) },
  multiplayer(command: Data & { kind: string }, bytes?: Uint8Array, large = false): boolean {
    const text = encodeData(command, "multiplayer")
    const switching = ["join", "host", "leave", "reconnect"].includes(command.kind)
    const problem = bytes === undefined ? engine(switching ? "multiplayer_session" : "multiplayer", text) :
      engine(large ? "multiplayer_transfer" : "multiplayer", text,
        bytes.byteOffset === 0 && bytes.byteLength === bytes.buffer.byteLength ? bytes.buffer as ArrayBuffer : bytes.slice().buffer)
    if (problem === "full") return false
    if (typeof problem === "string" && problem) throw new Refusal(problem)
    return true
  },
  multiplayerBytes(): Uint8Array {
    const answer = engine("multiplayer_bytes", "")
    if (!(answer instanceof ArrayBuffer)) throw new Refusal("missing binary multiplayer input")
    return new Uint8Array(answer)
  },
  multiplayerInvite(): string { return ask("multiplayer_invite", "") as string },
  storageEnabled(): boolean { return numbers("storage_enabled").length !== 0 },
  storage(action: "read" | "write" | "list" | "entries" | "remove", text = ""): string {
    const answer = ask(`storage_${action}`, text) as string
    if (answer.startsWith("error: ")) throw new Refusal(`storage ${action} failed: ${answer.slice(7)}`)
    return answer
  },
  thumbnail(action: "capture" | "remove", name: string): void {
    const error = ask(`thumbnail_${action}`, name)
    if (typeof error === "string" && error) throw new Refusal(`thumbnail ${action} failed: ${error}`)
  },
  quit(): void { ask("quit") },
  /** Shakes the gamepad, from 0 to 1. */
  rumble(much: number, seconds: number): void { ask("rumble", "", [much, seconds]) },
  /** Gives the mouse back to the system. */
  release(): void { ask("release") },
  /** All loose things and bodies as they move, and back to that. It tells whether that is of this place. */
  motion(): string { return ask("motion") as string },
  bringMotion(text: string): boolean { return numbers("bring_motion", text).length > 0 },
  /** The loose things that move, with their speed and their spin about each axis, and a movement like that for one of them. */
  speeds(): { thing: number; speed: V3; spin: V3 }[] {
    const n = numbers("speeds"), out = []
    for (let i = 0; i < n.length; i += 7) out.push({ thing: n[i]!, speed: [n[i + 1]!, n[i + 2]!, n[i + 3]!] as V3, spin: [n[i + 4]!, n[i + 5]!, n[i + 6]!] as V3 })
    return out
  },
  moveAs(thing: number, speed: V3, spin: V3): void { ask("move_as", "", [thing, ...speed, ...spin]) },
  /** The player's body in the middle of a movement. */
  standAs(at: V3, speed: V3, grounded: boolean, swims = false, placed = false): void { ask("stand_as", "", [...at, ...speed, grounded ? 1 : 0, swims ? 1 : 0, placed ? 1 : 0]) },

  /** Lets the engine draw a frame of a test that plays again, for eyes that look there. Returns whether the test goes on. */
  frame(yaw: number, pitch: number): boolean { return numbers("frame", "", [yaw, pitch])[0] !== 0 },

  // --- Kernels

  /** Runs a kernel on bytes, and returns those that it made, or why it stopped, as JSON. */
  kernel(name: string, given: ArrayBuffer[]): ArrayBuffer | string { return engine("kernel", name, ...given) as ArrayBuffer | string },
  /** Writes a call into a file, to run it again, and returns the path. */
  keepCall(name: string, header: object, given: ArrayBuffer[]): string { return engine("keep_call", `${name}\n${JSON.stringify(header)}`, ...given) as string },
  /** The bytes of the call that is to run again. */
  keptCall(): ArrayBuffer { return ask("kept_call") as ArrayBuffer },

  // --- Files

  /** What is there without a game: models with their sizes, and figures. */
  library(): string { return ask("library") as string },
  /** The text of a file that the compiler wrote, or an empty one. */
  file(path: string): string { return ask("file", path) as string },
}

/** What a character does beside walking. */
export const DOING = { stand: 0, talk: 1, phone: 2, sit: 3, lie: 4, ride: 5 } as const
