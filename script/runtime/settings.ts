/** What a player chose in the settings. The engine keeps it in a file for each player, and a test begins with what is usual. */
import type { Files } from "./defs.js"
import { host } from "./host.js"
import { Refusal, unknown } from "./refusal.js"
import { buttonOf, isButton, printed, usualButtons } from "./buttons.js"
import type { Button, Device } from "./buttons.js"

export interface Settings {
  volume: number; music: number; speech: number; effects: number
  mouse_speed: number; invert_look: boolean
  stick_speed: number; invert_stick: boolean; rumble: boolean
  upscaling: string; frame_generation: string; photo_look: boolean; resolution: string; detail: string; full_screen: boolean; subtitles: number; interface_size: number; camera_shake: boolean
  language: string
  keys: Readonly<Record<string, string>>
}
/** `buttons` has the button of a gamepad for each action that is on one. Rules read and write it with `keys`. */
type Preferences = Record<string, number | string | boolean>
interface Kept extends Settings { buttons: Readonly<Record<string, Button>>; preferences: Preferences }
export type SavedSettings = Partial<Kept>
const matches = (initial: unknown, value: unknown): boolean => typeof value === typeof initial && (typeof value === "string" || typeof value === "boolean" || Number.isFinite(value))
// The settings show these in this order: from automatic to the most.
export const UPSCALINGS = ["auto", "ultra_performance", "performance", "balanced", "quality", "native"] as const
export const DETAILS = ["auto", "low", "high"] as const
export const GENERATIONS = ["auto", "off", "on"] as const
/** What waits for the save button of the settings. All else can be heard and seen while it is chosen. */
const ON_SAVE = ["resolution", "upscaling", "frame_generation", "photo_look", "detail", "full_screen"] as const
export type Upscaling = (typeof UPSCALINGS)[number]
const RANGES: Readonly<Record<string, readonly [least: number, most: number]>> = { volume: [0, 1], music: [0, 1], speech: [0, 1], effects: [0, 1], mouse_speed: [0.1, 5], stick_speed: [0.1, 5], subtitles: [0.5, 2], interface_size: [0.7, 1.4] }
/** What each action of the engine is on. The engine's side goes by these, whatever a player put in their place. */
const ACTIONS: Readonly<Record<string, string>> = { forward: "w", back: "s", left: "a", right: "d", run: "shift", sneak: "ctrl", jump: "space", use: "e", throw: "q" }
/** Keys that an action can be on. */
const KEYS = new Set([..."abcdefghijklmnopqrstuvwxyz1234567890-=[];',./\\", "tab", "space", "shift", "ctrl", "up", "down", "left", "right", "return"])

/** What `forward`, `back`, `left` and `right` are on for a gamepad. */
const WALKS = "left stick"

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

class Choices {
  private readonly files: Files
  private readonly now: Kept
  /** What the player used last, which hints name the keys of. */
  private device: Device = "keys"
  private names: Readonly<Record<string, string>> | null = null
  /** Whether the engine is told, which it is only for whoever plays. */
  private readonly tells: boolean
  private changed = false
  /** While the settings are open, all as it was saved last. */
  private saved: Kept | null = null
  /** The upscaling that the engine was told last, and the one before. */
  private told: readonly [before: string, last: string] = ["auto", "auto"]
  /** The upscaling that the graphics card can’t do, until another one is chosen. */
  private lacks: string | null = null
  /** The object that rules and screens get. */
  readonly face: Settings
  readonly preferences: Preferences

  constructor(files: Files, given: SavedSettings | null, tells: boolean) {
    this.files = files
    this.tells = tells
    const languages = [...files.texts.keys()], first = mainLanguage(files)
    this.now = {
      volume: 1, music: 1, speech: 1, effects: 1, mouse_speed: 1, invert_look: false, stick_speed: 1, invert_stick: false, rumble: true, upscaling: "auto", frame_generation: "auto", photo_look: true, resolution: "auto", detail: "auto", full_screen: false, subtitles: 1, interface_size: 1, camera_shake: true,
      language: first, keys: this.usualKeys(), buttons: usualButtons(ownKeys(files)), preferences: { ...files.game.preferences },
    }
    // Replace the record on every edit so snapshots taken when entering the settings stay immutable.
    this.preferences = {}
    for (const [key, initial] of Object.entries(this.now.preferences)) {
      if (!matches(initial, initial)) throw new Refusal(`preferences.${key} needs a string, boolean or finite number`, { at: "game.ts" })
      const value = given?.preferences?.[key]
      if (value !== undefined && matches(initial, value)) this.now.preferences[key] = value
      Object.defineProperty(this.preferences, key, {
        enumerable: true, get: () => this.now.preferences[key],
        set: (v: unknown) => {
          if (!matches(initial, v)) throw new Refusal(`preferences.${key} needs a ${typeof initial}`, { example: `world.preferences.${key} = ${JSON.stringify(initial)}` })
          this.keep("preferences", { ...this.now.preferences, [key]: v })
        },
      })
    }
    Object.preventExtensions(this.preferences)
    // What does not fit this version of the game stays as it is usual.
    for (const [name, v] of Object.entries(given ?? {})) {
      try {
        if (name === "language" && !languages.includes(v as string)) this.now.language = languages.find(l => l === String(v).split("_")[0]) ?? first
        else if (name === "keys") this.now.keys = { ...this.now.keys, ...Object.fromEntries(Object.entries(v as object).filter(([a, k]) => a in this.now.keys && KEYS.has(k as string))) } as Settings["keys"]
        else if (name === "buttons") this.now.buttons = { ...this.now.buttons, ...Object.fromEntries(Object.entries(v as object).filter(([a, b]) => a in this.now.keys && isButton(b as string))) } as Kept["buttons"]
        else if (name !== "preferences" && Object.hasOwn(this.now, name)) this.put(name as keyof Settings, v)
      } catch (e) { if (!(e instanceof Refusal)) throw e }
    }
    this.changed = false
    const face = {}
    for (const name of Object.keys(this.now).filter(n => n !== "buttons" && n !== "preferences") as (keyof Settings)[]) Object.defineProperty(face, name, { enumerable: true, get: () => (name === "keys" ? this.shown() : this.now[name]), set: (v: unknown) => { this.put(name, v) } })
    this.face = Object.preventExtensions(face) as Settings
  }
  usualKeys(): Record<string, string> { return { ...ACTIONS, ...Object.fromEntries(Object.entries(keyboardKeys(this.files)).map(([name, all]) => [name, all[0]!])) } }
  get buttons(): Readonly<Record<string, Button>> { return this.now.buttons }
  get by(): Device { return this.device }
  set by(device: Device) { if (device !== this.device) { this.device = device; this.names = null } }
  /** What each action is on, in the words of what the player used last. */
  private shown(): Readonly<Record<string, string>> {
    const by = this.device, { keys, buttons } = this.now
    if (by === "keys") return this.names ??= { walk: [keys["forward"], keys["left"], keys["back"], keys["right"]].map(k => k!.toUpperCase()).join(" "), look: "mouse", ...keys }
    return this.names ??= { walk: WALKS, look: "right stick", ...Object.fromEntries(Object.entries(keys).map(([action, key]) => { const b = buttons[action]; return [action, b ? printed(by, b) : ["forward", "back", "left", "right"].includes(action) ? WALKS : key] })) }
  }

  private put(name: keyof Settings, v: unknown): void {
    const range = RANGES[name], example = { example: `world.settings.${name} = ${JSON.stringify(this.now[name])}` }
    if (range && !(typeof v === "number" && v >= range[0] && v <= range[1])) throw new Refusal(`settings.${name} goes from ${range[0]} to ${range[1]}, and not to ${JSON.stringify(v)}`, example)
    if (typeof this.now[name] === "boolean" && typeof v !== "boolean") throw new Refusal(`settings.${name} is true or false, and not ${JSON.stringify(v)}`, example)
    if (name === "upscaling" && !UPSCALINGS.includes(v as Upscaling)) throw unknown("upscaling", String(v), UPSCALINGS, example)
    if (name === "frame_generation" && !(GENERATIONS as readonly unknown[]).includes(v)) throw unknown("frame_generation", String(v), GENERATIONS, example)
    if (name === "detail" && !(DETAILS as readonly unknown[]).includes(v)) throw unknown("detail", String(v), DETAILS, example)
    if (name === "resolution" && !/^(auto|\d{3,5}x\d{3,5})$/.test(String(v))) throw new Refusal(`settings.resolution is "auto" or a width and a height, and not ${JSON.stringify(v)}`, { example: 'world.settings.resolution = "1920x1080"' })
    if (name === "language" && !this.files.texts.has(v as string) && this.files.texts.size) throw unknown("language", String(v), [...this.files.texts.keys()])
    if (name === "keys") return this.putKeys(v as object)
    this.keep(name, v)
  }
  private keep(name: keyof Kept, v: unknown): void {
    if (JSON.stringify(this.now[name]) === JSON.stringify(v)) return
    ;(this.now as unknown as Record<string, unknown>)[name] = v
    if (name === "upscaling") this.lacks = null
    this.names = null
    this.changed = true
  }
  /** Takes over what a rule changed among the keys that it was shown. A button of a gamepad goes beside the key of its action. */
  private putKeys(all: object): void {
    const keys = { ...this.now.keys }, buttons = { ...this.now.buttons }, shown = this.shown()
    for (const [action, key] of Object.entries(all) as [string, string][]) {
      if (key === shown[action]) continue
      if (!(action in keys)) throw unknown("action", action, Object.keys(keys))
      const button = KEYS.has(key) ? null : buttonOf(this.device === "keys" ? "xbox" : this.device, String(key))
      if (KEYS.has(key)) keys[action] = key
      else if (button && button !== "pad_menu") buttons[action] = button
      else throw unknown("key", String(key), [...KEYS, ...Object.values(usualButtons({}))])
    }
    this.keep("keys", keys)
    this.keep("buttons", buttons)
  }
  /** Puts an action on a key. Another one that was on it gets the key that this one had. */
  bind(action: string, key: string): void {
    if (isButton(key)) {
      const { [action]: had, ...rest } = this.now.buttons, buttons: Record<string, Button> = rest, other = Object.keys(buttons).find(a => buttons[a] === key)
      if (other !== undefined && had) buttons[other] = had
      if (action in ACTIONS && !had) return
      this.keep("buttons", { ...buttons, [action]: key })
      return
    }
    if (!KEYS.has(key)) return
    const keys = { ...this.now.keys }, other = Object.keys(keys).find(a => a !== action && keys[a] === key)
    if (other !== undefined) keys[other] = keys[action]!
    keys[action] = key
    this.keep("keys", keys)
  }
  /** All settings as they are usual, but for the language. */
  reset(): void { const { language, ...rest } = new Choices(this.files, null, false).now; for (const [n, v] of Object.entries(rest)) this.keep(n as keyof Kept, v); this.put("language", language === "" ? language : this.now.language) }

  /**
   * What each key of the keyboard counts as for the engine and the rules, which go by the usual keys. A key without an entry is itself, and
   * one with an empty text does nothing.
   */
  private counts(): Record<string, string> {
    const usual = this.usualKeys(), out: Record<string, string> = {}
    for (const [action, key] of Object.entries(usual)) if (this.now.keys[action] !== key) out[key] = ""
    if (this.now.keys["sneak"] !== usual["sneak"]) out["c"] = ""
    for (const [action, key] of Object.entries(this.now.keys)) if (usual[action] !== undefined) { if (key !== usual[action]) out[key] = usual[action]; else delete out[key] }
    return out
  }
  /** Notes whether the settings are open. What was not saved is gone when they close. */
  follow(open: boolean): void {
    if (open) { this.saved ??= { ...this.now }; return }
    if (this.saved === null) return
    this.drop()
    this.saved = this.lacks = null
  }
  /** Whether something was changed in the settings and not saved. */
  get unsaved(): boolean { return this.saved !== null && JSON.stringify(this.saved) !== JSON.stringify(this.now) }
  save(): void {
    if (!this.unsaved) return
    this.saved = { ...this.now }
    this.changed = true
  }
  /** Goes back to what was saved. */
  drop(): void {
    if (!this.unsaved) return
    Object.assign(this.now, this.saved)
    this.names = null
    this.changed = true
  }
  get refused(): string | null { return this.lacks }
  /** Goes back to the upscaling before, since the graphics card can’t do the one that the engine was told. */
  refuse(): void {
    const [before, last] = this.told, to = before === last ? "auto" : before
    if (this.now.upscaling === last) this.now.upscaling = to
    if (this.saved?.upscaling === last) this.saved.upscaling = to
    this.told = [to, to]
    this.lacks = last
    this.changed = true
  }
  /** Tells the engine when something changed, to apply it, and to keep it once it is saved. */
  tell(always = false): void {
    if (!this.tells || !(this.changed || always)) return
    this.changed = false
    const { unsaved, saved } = this
    const all = { ...this.now, ...(unsaved ? Object.fromEntries(ON_SAVE.map(name => [name, saved![name]])) as Pick<Kept, (typeof ON_SAVE)[number]> : {}) }
    if (all.upscaling !== this.told[1]) this.told = [this.told[1], all.upscaling]
    const { preferences, ...native } = all
    host.settings({ ...native, ...(Object.keys(preferences).length ? { preferences } : {}), counts: this.counts(), ...(unsaved ? { tries: true } : {}) })
  }
}

export const mainLanguage = (files: Files): string => [...files.texts].find(([, t]) => t.main)?.[0] ?? ""

let choices: Choices
/** What enlarges the picture, or an empty text where that has no name that players know. */
let upscaler = ""
export const upscalerName = (): string => upscaler
/** Whether the graphics card makes up frames between drawn ones. */
let makes = false
export const makesFrames = (): boolean => makes
/** Whether the graphics card has DLSS 5. */
let paints = false
export const hasPhotoLook = (): boolean => paints
/** The detail that was chosen when the game was opened. Another one comes with the next start. */
let opened = "auto"
export const detailNow = (): string => opened
/** The sizes of the picture that the settings offer, and the one that was chosen when the game was opened. Another one comes with the next start. */
let sizes: readonly string[] = [], size = "auto"
export const resolutions = (): readonly string[] => (sizes.length === 0 ? [] : [...new Set(["auto", ...sizes, choices.face.resolution])])
export const resolutionNow = (): string => size
/** Begins with the settings that a player has, or with the usual ones for a test. */
export function useSettings(files: Files, given: SavedSettings | null, tells: boolean, enlarges = "", detail = "auto", photo = false, offered: readonly string[] = [], resolution = "auto", frames = false): void { upscaler = enlarges; makes = frames; paints = photo; opened = detail; sizes = offered; size = resolution; choices = new Choices(files, given, tells); choices.tell(true) }
export const settings = (): Choices => choices
export const actionsOf = (files: Files): string[] => [...Object.keys(ACTIONS), ...Object.keys(files.game.keys ?? {})]
