/** Live device controls. Nothing here reads or writes player storage. */
import type { Files } from "./defs.js"
import type { LocalGamepad } from "ichor"
import type { PadInput } from "./pads.js"
import { host } from "./host.js"
import { Refusal, unknown } from "./refusal.js"
import { isButton, printed, usualButtons } from "./buttons.js"
import type { Button, Device } from "./buttons.js"

export interface Hardware {
  upscaler?: string
  frames?: boolean
  paints?: boolean
  detail?: string
  sizes?: string[]
  resolution?: string
  upscaling?: string
  photo_look?: boolean
}

let hardware: Hardware | null = null
let dirty = false
let languages: string[] = []
let by: Device = "keys"
let capture: string | null = null
let previous = "auto", applied = "auto", refused: string | null = null

/** Only values with setters go to the native backend. */
function control<T>(name: string, initial: T, valid: (v: T) => boolean = () => true): PropertyDescriptor {
  let value = initial
  return {
    enumerable: true, get: () => value,
    set(v: T) {
      if (typeof v !== typeof initial || !valid(v)) throw new Refusal(`invalid ${name}: ${JSON.stringify(v)}`)
      if (value !== v) {
        if (name === "upscaling") refused = null
        value = v
        dirty = true
      }
    },
  }
}
const range = (name: string, min: number, max: number): PropertyDescriptor => control(name, 1, n => n >= min && n <= max)
const levels = { volume: 1, music: 1, speech: 1, effects: 1 }
export const audio = Object.defineProperties({ ...levels }, Object.fromEntries(Object.keys(levels).map(k => [k, range(k, 0, 1)])))

const video = { upscaling: "auto", frame_generation: "auto", photo_look: true, full_screen: false, camera_shake: true }
export const graphics = Object.defineProperties({
  ...video,
  get resolution() { return hardware?.resolution ?? "auto" },
  get resolutions() { return ["auto", ...new Set(hardware?.sizes ?? [])] },
  get detail() { return hardware?.detail ?? "auto" },
  get upscaler() { return hardware?.upscaler ?? "" },
  get supportsFrameGeneration() { return hardware?.frames ?? false },
  get supportsPhotoLook() { return hardware?.paints ?? false },
  get rejectedUpscaling() { return refused },
}, {
  upscaling: control("upscaling", "auto", v => ["auto", "ultra_performance", "performance", "balanced", "quality", "native"].includes(v)),
  frame_generation: control("frame generation", "auto", v => ["auto", "off", "on"].includes(v)),
  photo_look: control("photo look", true), full_screen: control("full screen", false), camera_shake: control("camera shake", true),
})

export const ui = Object.defineProperties({
  scale: 1, subtitles: 1, language: "",
  get languages() { return [...languages] },
}, {
  scale: range("interface scale", 0.7, 1.4), subtitles: range("subtitle scale", 0.5, 2),
  language: control("language", "", v => languages.length ? languages.includes(v) : v === ""),
})

const ACTIONS: Readonly<Record<string, string>> = { forward: "w", back: "s", left: "a", right: "d", run: "shift", sneak: "ctrl", jump: "space", use: "e", throw: "q" }
/** Keys that an action can be on. */
const KEYS = new Set([..."abcdefghijklmnopqrstuvwxyz1234567890-=[];',./\\", "click", "right_click", "middle_click", "tab", "space", "shift", "ctrl", "up", "down", "left", "right", "return"])

type Keys = Readonly<Record<string, readonly string[]>>
/** Makes something out of the files of a game when it is asked for, and keeps it for each tick that asks again. */
function once<T extends object>(make: (files: Files) => T): (files: Files) => T {
  const made = new WeakMap<Files, T>()
  return files => { let x = made.get(files); if (!x) made.set(files, (x = make(files))); return x }
}
/** All that each of the game's own actions is on, as game.ts has it. */
export const ownKeys = once((files): Keys => Object.fromEntries(Object.entries(files.game.keys ?? {}).map(([name, k]) => [name, typeof k === "string" ? [k] : k])))
/** The same without the buttons of a gamepad. */
export const keyboardKeys = once((files): Keys => Object.fromEntries(Object.entries(ownKeys(files)).map(([name, all]) => [name, all.filter(k => !isButton(k))])))
/** All keys of the keyboard that they are on. */
export const takenKeys = once((files): readonly string[] => Object.values(keyboardKeys(files)).flat())

let defaults: Record<string, string> = {}, defaultButtons: Record<string, Button> = {}
let keys: Record<string, string> = {}, buttons: Record<string, Button> = {}
let labels: Readonly<Record<string, string>> | null = null

function shown(): Readonly<Record<string, string>> {
  if (labels) return labels
  const walk = ["forward", "left", "back", "right"], device = by
  if (device === "keys") return labels = Object.freeze({ walk: walk.map(k => keys[k]!.toUpperCase()).join(" "), look: "mouse", ...keys })
  return labels = Object.freeze({ walk: "left stick", look: "right stick", ...Object.fromEntries(Object.entries(keys).map(([action, key]) => {
    const button = buttons[action]
    return [action, button ? printed(device, button) : walk.includes(action) ? "left stick" : key]
  })) })
}

function bind<T extends string>(map: Record<string, T>, action: string, key: T): void {
  const before = map[action]
  if (!before) throw unknown("action", action, Object.keys(map))
  if (before === key) return
  const other = Object.keys(map).find(a => map[a] === key)
  if (other) map[other] = before
  map[action] = key
  labels = null
  dirty = true
}

const controls = { mouse_speed: 1, invert_look: false, stick_speed: 1, invert_stick: false, rumble: true }
let gamepads: readonly LocalGamepad[] = []
let keyboard: { pressed: readonly string[]; down: readonly string[] } = { pressed: [], down: [] }
let primaryPad: "auto" | number | null = "auto"

/** Keep each device's input independent of menu handling and action bindings. */
export function readDevices(i: { keys: string[]; down?: string[]; pad?: PadInput; gamepads?: (Partial<LocalGamepad> & { id: number })[] }): void {
  keyboard = { pressed: i.keys, down: i.down ?? [] }
  gamepads = (i.gamepads ?? []).map(p => ({
    id: p.id, make: p.make ?? "xbox", pressed: p.pressed ?? [], down: p.down ?? [],
    left: p.left ?? [0, 0], right: p.right ?? [0, 0], pulls: p.pulls ?? [0, 0],
  }))
  if (primaryPad === "auto") return
  const chosen = gamepads.find(p => p.id === primaryPad)
  if (chosen) i.pad = chosen
  else delete i.pad
}

export const input = Object.defineProperties({
  ...controls,
  get keyboard() { return keyboard },
  get gamepads() { return gamepads },
  get primaryPad() { return primaryPad },
  set primaryPad(id: "auto" | number | null) {
    if (id !== "auto" && id !== null && !(Number.isSafeInteger(id) && id >= 0 && id <= 0xffffffff)) throw new Refusal("invalid gamepad ID")
    primaryPad = id
    dirty = true
  },
  get device() { return by },
  get keys() { return shown() },
  get actions() { return Object.keys(by === "keys" ? keys : buttons) },
  get bindings() { return { keys: { ...keys }, buttons: { ...buttons } } },
  get capturing() { return capture },
  capture(action: string | null) {
    if (action !== null && !this.actions.includes(action)) throw unknown("action", action, this.actions)
    capture = action
  },
  bind(action: string, key: string) {
    if (isButton(key) && key !== "pad_menu") bind(buttons, action, key)
    else if (KEYS.has(key)) bind(keys, action, key)
    else throw new Refusal(`unknown key or button "${key}"`)
  },
  resetBindings() {
    keys = { ...defaults }
    buttons = { ...defaultButtons }
    labels = capture = null
    dirty = true
  },
}, {
  mouse_speed: range("mouse speed", 0.1, 5), stick_speed: range("stick speed", 0.1, 5),
  invert_look: control("invert look", false), invert_stick: control("invert stick", false), rumble: control("rumble", true),
})

export const padButtons = (): Readonly<Record<string, Button>> => buttons
export function setDevice(device: Device): void { if (device !== by) { by = device; labels = null } }

/** Translate physical keys to the actions used by the simulation. */
function remapping(): Record<string, string> {
  const out: Record<string, string> = {}
  for (const [action, key] of Object.entries(defaults)) if (keys[action] !== key) out[key] = ""
  if (keys["sneak"] !== defaults["sneak"]) out["c"] = ""
  for (const [action, key] of Object.entries(keys)) {
    if (key !== defaults[action]) out[key] = defaults[action]!
    else delete out[key]
  }
  return out
}

export function useDevices(files: Files, info: Hardware | null): void {
  hardware = info
  primaryPad = "auto"
  gamepads = []
  keyboard = { pressed: [], down: [] }
  languages = [...files.texts.keys()]
  by = "keys"
  previous = applied = "auto"
  defaults = { ...ACTIONS, ...Object.fromEntries(Object.entries(keyboardKeys(files)).map(([name, all]) => [name, all[0] ?? ""])) }
  defaultButtons = usualButtons(ownKeys(files))
  input.resetBindings()
  Object.assign(input, controls)
  Object.assign(audio, levels)
  Object.assign(graphics, video, { upscaling: info?.upscaling ?? "auto", photo_look: info?.photo_look ?? true })
  Object.assign(ui, { scale: 1, subtitles: 1, language: [...files.texts].find(([, t]) => t.main)?.[0] ?? languages[0] ?? "" })
  refused = null
}

export function rejectUpscaling(): void {
  const choice = applied
  graphics.upscaling = previous === applied ? "auto" : previous
  previous = applied = graphics.upscaling
  refused = choice
  dirty = true
}

export function flushDevices(): void {
  if (!hardware || !dirty) return
  dirty = false
  if (graphics.upscaling !== applied) { previous = applied; applied = graphics.upscaling }
  const { upscaling, frame_generation, photo_look, full_screen, camera_shake } = graphics
  host.devices({ ...audio, upscaling, frame_generation, photo_look, full_screen, camera_shake,
    mouse_speed: input.mouse_speed, invert_look: input.invert_look, counts: remapping(), primaryPad })
}
