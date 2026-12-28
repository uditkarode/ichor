/** The screens of a game while it runs: which of them show, what the mouse and the keys do with them, and what is drawn. */
import { hasPointer } from "./camera.js"
import type { Files } from "./defs.js"
import { host } from "./host.js"
import { fonts } from "./metrics.js"
import { overlays } from "./overlay.js"
import { Refusal } from "./refusal.js"
import { buttonNames, buttons, find, inspect, jsx, lay, mark_numbers, marks, paint, press, problems, same, written } from "./ui.js"
import type { Act, Laid, Means, Sights, Target, View } from "./ui.js"
import { clamp } from "./vec.js"
import type { World } from "./world.js"

/** What someone does with a screen in one frame: how far the mouse went, whether it was pressed, the wheel, and keys. */
export interface Handling { mouse: readonly [number, number]; click: boolean; wheel: number; keys: readonly string[] }

/** What keys do while the mouse is free, apart from those that the game has a use for. */
const KEYS: Readonly<Record<string, "up" | "down" | "left" | "right" | "next" | "enter">> = { w: "up", s: "down", a: "left", d: "right", tab: "next", return: "enter", space: "enter", e: "enter" }
/** Seconds between two checks of how the screens look in a test. */
const LOOKS_AGAIN = 2
/** Frames that a line from the engine shows for. */
const NOTED = 180

const noted = (line: string): JSX.Element => jsx("box", {
  style: { position: "absolute", top: 40, left: 0, right: 0, alignItems: "center" } satisfies JSX.Style,
  children: jsx("box", { style: { padding: 14, borderRadius: 8, backgroundColor: "#000000cc" } satisfies JSX.Style, children: jsx("text", { style: { fontSize: 24, color: "#ffffff" } satisfies JSX.Style, children: line }) }),
})

/** What a mark is over, for the engine: a point, a thing by its number, or someone, who is counted as in `host.hold`. */
function target(w: World, over: string | readonly [number, number, number]): Target {
  if (typeof over !== "string") return [0, ...over]
  const thing = w.numberOf(over)
  if (thing >= 0) return [1, thing, 0, 0]
  if (over === "player") return [2, 1, 0, 0]
  const person = w.s.people.findIndex(p => p.name === over)
  return person >= 0 ? [2, person + 2, 0, 0] : [0, ...w.point(over)]
}

export class Screens {
  private readonly files: Files
  private readonly means: Means
  private views: View[] = []
  private laid: Laid | null = null
  private size: [number, number] = [1920, 1080]
  /** Where the mouse is, in pixels of the picture, while it is free, and whether it moved since then. */
  private pointer: [number, number] | null = null
  private pointed = false
  private stale = true
  /** Whether what shows is other than what `picture` gave last. */
  changed = true
  /** For tests: the screens that were looked at, when, and what was wrong. */
  private readonly checked = new Map<string, number>()
  /** A line from the engine for the player, and for how many more frames it shows. It is no part of the game. */
  private line = ""
  private left = 0
  private w: World | null = null

  constructor(files: Files) {
    this.files = files
    this.means = { fonts, pictures: files.screens.size ? host.pictures() : [], find: over => target(this.w!, over) }
  }

  /** Works out what shows now. */
  update(w: World): void {
    this.w = w
    const event = { world: w.face, player: w.playerFace }
    const views: View[] = []
    let paused = false
    const film = w.s.cutscene !== null
    for (const [name, def] of this.files.screens) {
      // In a cutscene there are only the screens that say so, and these two are for what they are named after.
      if (name === "captions" ? !film : name === "dialogue" ? !w.s.talk : film && !def.cutscenes) continue
      if (def.show && w.call(`${name}.show`, def.show, event) !== true) continue
      const root = w.call(`${name}.view`, def.view, event) as View["root"] | undefined
      if (!root) continue
      views.push({ name, layer: def.layer ?? 0, root })
      if (def.pauses) paused = true
    }
    views.push(...overlays(w))
    if (this.left > 0) {
      if (--this.left === 0) this.stale = true
      else views.push({ name: "note", layer: 1000, root: noted(this.line) })
    }
    const { focus, scroll } = w.s.screens
    const moved = !this.laid || focus !== this.laid.held.focus || scroll !== this.laid.held.scroll
    if (!this.stale && !moved && same(views, this.views)) return
    this.views = views
    this.stale = false
    try { this.laid = lay(views, ...this.size, this.means, { focus, scroll }) } catch (error) { w.fail("screens", error); return }
    w.s.screens = { ...this.laid.held, scroll: { ...this.laid.held.scroll }, paused }
    this.laid = { ...this.laid, held: w.s.screens }
    this.changed = true
  }

  /** Whether the mouse belongs to the screens. */
  isFree(w: World): boolean { return w.s.screens.paused || hasPointer(w) || w.s.talk?.chooses === true || (w.s.stage !== "play" && this.laid !== null && buttons(this.laid).length > 0) }

  resize(width: number, height: number): void {
    if (this.size[0] === width && this.size[1] === height) return
    this.size = [width, height]
    this.stale = true
  }

  /** Where the mouse is in the picture. */
  get mouse(): readonly [number, number] { return this.pointer ?? [this.size[0] / 2, this.size[1] / 2] }
  /** Takes what someone did while the mouse is free. Tells whether a button took the click. */
  handle(w: World, h: Handling): boolean {
    if (!this.laid) return false
    const [width, height] = this.size
    const at = (this.pointer ??= [width / 2, height / 2])
    if (h.mouse[0] || h.mouse[1]) {
      this.pointed = true
      at[0] = clamp(at[0] + h.mouse[0], 0, width - 1)
      at[1] = clamp(at[1] + h.mouse[1], 0, height - 1)
      this.act(w, { point: [at[0], at[1]] })
    }
    if (h.wheel) this.act(w, { wheel: h.wheel, at: [at[0], at[1]] })
    const taken = h.click && this.act(w, { click: [at[0], at[1]] })
    for (const k of h.keys) { const go = KEYS[k]; if (go) this.act(w, { go }) }
    return taken
  }
  private act(w: World, a: Act): boolean {
    const { held, pressed } = press(this.laid!, a)
    if (held !== this.laid!.held) { w.s.screens = { ...w.s.screens, focus: held.focus, scroll: { ...held.scroll } }; this.update(w) }
    if (pressed?.press) w.call(pressed.path.split("/")[0]!, pressed.press, {})
    return pressed !== null && pressed !== undefined
  }

  /** All that can be read on the screens now, in one line. */
  text(w: World): string { this.update(w); return this.laid ? written(this.laid, this.sights(w)) : "" }
  /** Where the marks are in a picture from the player's camera. */
  private sights(w: World): Sights {
    const all = this.laid ? marks(this.laid) : []
    if (!all.length) return new Map()
    const { heading, pitch } = w.s.player
    const { width, height, scale } = this.laid!
    const got = host.sights(width, height, heading, pitch, w.shoulder, all.map(m => mark_numbers(m, scale)))
    return new Map(all.map((m, i) => [m, got[i]!]))
  }
  /** The buttons that can be pressed now, by what `click` finds them with. */
  buttons(): string[] { return this.laid ? buttonNames(this.laid) : [] }
  /** Presses the button with that text, for bots. */
  click(w: World, text: string): void {
    this.update(w)
    if (!this.laid) throw new Refusal(`there is no button "${text}", since no screen shows`)
    w.call(text, find(this.laid, text).press ?? undefined, {})
  }

  /** Shows a line at the top of the picture for a while. */
  note(line: string): void { this.line = line; this.left = NOTED; this.stale = true }

  /** The picture of the screens, with the mouse when it is free. */
  picture(free: boolean): number[] {
    this.changed = false
    if (!this.laid) return []
    const out = this.views.length ? paint(this.laid) : [...this.size]
    if (!free) { this.pointer = null; this.pointed = false }
    const p = this.w?.s.pointer
    if (!free || (!p && (!this.pointer || !this.pointed))) return this.views.length ? out : []
    const [x, y] = this.pointer ?? [this.size[0] / 2, this.size[1] / 2]
    const r = Math.max(this.size[1] / 150, 4) * (p?.over && p.over === this.w!.s.player.target ? 1.6 : 1)
    return [...out, 1, Math.round(x - r), Math.round(y - r), Math.round(r * 2), Math.round(r * 2), Math.round(r), Math.max(Math.round(r / 4), 1), 0xffffffff, 0x000000c0]
  }

  /** The screens as text, and what is wrong with them. */
  told(w: World): { screens: string; problems: { why: string; at: string; example: string }[] } {
    this.stale = true
    this.update(w)
    return { screens: this.laid ? inspect(this.laid, this.sights(w)) : "", problems: this.wrong(w) }
  }
  private wrong(w: World): { why: string; at: string; example: string }[] {
    const { focus, scroll } = w.s.screens
    return problems(this.views, this.means, { focus, scroll }).map(p => ({ why: `${p.element}: ${p.why} (at ${p.at.join(", ")})`, at: `ui/${/\(([^/)]+)/.exec(p.element)?.[1] ?? ""}.tsx`, example: p.change }))
  }
  /** Looks at the screens in a test: those that were not there yet, and the others now and then. */
  check(w: World): { why: string; at: string; example: string }[] {
    const key = this.views.map(v => v.name).join(" ")
    const last = this.checked.get(key)
    if (!key || (last !== undefined && w.s.time - last < LOOKS_AGAIN)) return []
    this.checked.set(key, w.s.time)
    return this.wrong(w)
  }
}
