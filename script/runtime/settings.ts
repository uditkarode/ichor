/** What a player chose in the settings. The engine keeps it in a file for each player, and a test begins with what is usual. */
import type { Files } from "./defs.js"
import { host } from "./host.js"
import { Refusal, unknown } from "./refusal.js"

export interface Settings {
  volume: number; music: number; speech: number; effects: number
  mouse_speed: number; invert_look: boolean
  quality: string; full_screen: boolean; subtitles: number; interface_size: number; camera_shake: boolean
  language: string
  keys: Readonly<Record<string, string>>
}
export const QUALITIES = ["auto", "low", "medium", "high"]
const RANGES: Readonly<Record<string, readonly [least: number, most: number]>> = { volume: [0, 1], music: [0, 1], speech: [0, 1], effects: [0, 1], mouse_speed: [0.1, 5], subtitles: [0.5, 2], interface_size: [0.7, 1.4] }
/** What each action of the engine is on. The engine's side goes by these, whatever a player put in their place. */
const ACTIONS: Readonly<Record<string, string>> = { forward: "w", back: "s", left: "a", right: "d", run: "shift", sneak: "ctrl", jump: "space", use: "e", throw: "q" }
/** Keys that an action can be on. */
const KEYS = new Set([..."abcdefghijklmnopqrstuvwxyz1234567890-=[];',./\\", "tab", "space", "shift", "ctrl", "up", "down", "left", "right", "return"])

class Choices {
  private readonly files: Files
  private readonly now: Settings
  /** Whether the engine is told, which it is only for whoever plays. */
  private readonly tells: boolean
  private changed = false
  /** The object that rules and screens get. */
  readonly face: Settings

  constructor(files: Files, given: Partial<Settings> | null, tells: boolean) {
    this.files = files
    this.tells = tells
    const languages = [...files.texts.keys()], first = mainLanguage(files)
    this.now = {
      volume: 1, music: 1, speech: 1, effects: 1, mouse_speed: 1, invert_look: false, quality: "auto", full_screen: false, subtitles: 1, interface_size: 1, camera_shake: true,
      language: first, keys: this.usualKeys(),
    }
    // What does not fit this version of the game stays as it is usual.
    for (const [name, v] of Object.entries(given ?? {})) {
      try {
        if (name === "language" && !languages.includes(v as string)) this.now.language = languages.find(l => l === String(v).split("_")[0]) ?? first
        else if (name === "keys") this.now.keys = { ...this.now.keys, ...Object.fromEntries(Object.entries(v as object).filter(([a, k]) => a in this.now.keys && KEYS.has(k as string))) } as Settings["keys"]
        else if (name in this.now) this.put(name as keyof Settings, v)
      } catch (e) { if (!(e instanceof Refusal)) throw e }
    }
    this.changed = false
    const face = {}
    for (const name of Object.keys(this.now) as (keyof Settings)[]) Object.defineProperty(face, name, { enumerable: true, get: () => this.now[name], set: (v: unknown) => { this.put(name, v) } })
    this.face = Object.preventExtensions(face) as Settings
  }
  usualKeys(): Record<string, string> { return { ...ACTIONS, ...this.files.game.keys } }

  private put(name: keyof Settings, v: unknown): void {
    const range = RANGES[name], example = { example: `world.settings.${name} = ${JSON.stringify(this.now[name])}` }
    if (range && !(typeof v === "number" && v >= range[0] && v <= range[1])) throw new Refusal(`settings.${name} goes from ${range[0]} to ${range[1]}, and not to ${JSON.stringify(v)}`, example)
    if (typeof this.now[name] === "boolean" && typeof v !== "boolean") throw new Refusal(`settings.${name} is true or false, and not ${JSON.stringify(v)}`, example)
    if (name === "quality" && !QUALITIES.includes(v as string)) throw unknown("quality", String(v), QUALITIES, example)
    if (name === "language" && !this.files.texts.has(v as string) && this.files.texts.size) throw unknown("language", String(v), [...this.files.texts.keys()])
    if (name === "keys") for (const [action, key] of Object.entries(v as object)) {
      if (!(action in this.now.keys)) throw unknown("action", action, Object.keys(this.now.keys))
      if (!KEYS.has(key as string)) throw unknown("key", String(key), [...KEYS])
    }
    if (JSON.stringify(this.now[name]) === JSON.stringify(v)) return
    ;(this.now as unknown as Record<string, unknown>)[name] = v
    this.changed = true
  }
  /** Puts an action on a key. Another one that was on it gets the key that this one had. */
  bind(action: string, key: string): void {
    if (!KEYS.has(key)) return
    const keys = { ...this.now.keys }, other = Object.keys(keys).find(a => a !== action && keys[a] === key)
    if (other !== undefined) keys[other] = keys[action]!
    keys[action] = key
    this.put("keys", keys)
  }
  /** All settings as they are usual, but for the language. */
  reset(): void { const { language, keys: _, ...rest } = new Choices(this.files, null, false).now; for (const [n, v] of Object.entries(rest)) this.put(n as keyof Settings, v); this.put("keys", this.usualKeys()); this.put("language", language === "" ? language : this.now.language) }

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
  /** Tells the engine when something changed, to apply it and to keep it. */
  tell(always = false): void {
    if (!this.tells || !(this.changed || always)) return
    this.changed = false
    host.settings({ ...this.now, counts: this.counts() })
  }
}

export const mainLanguage = (files: Files): string => [...files.texts].find(([, t]) => t.main)?.[0] ?? ""

let choices: Choices
/** Begins with the settings that a player has, or with the usual ones for a test. */
export function useSettings(files: Files, given: Partial<Settings> | null, tells: boolean): void { choices = new Choices(files, given, tells); choices.tell(true) }
export const settings = (): Choices => choices
export const actionsOf = (files: Files): string[] => [...Object.keys(ACTIONS), ...Object.keys(files.game.keys ?? {})]
