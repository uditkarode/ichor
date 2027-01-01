/** The screens of a game while it runs: which of them show, what the mouse and the keys do with them, and what is drawn. */
import { hasPointer } from "./camera.js"
import type { Files } from "./defs.js"
import { host } from "./host.js"
import { fonts } from "./metrics.js"
import { overlays } from "./overlay.js"
import { Moves } from "./moving.js"
import { Refusal, unknown } from "./refusal.js"
import { picturesThere } from "./thumbnails.js"
import { input, ui } from "./devices.js"
import { again, buttonNames, buttons, controlAt, FAMILIES, find, geometry, inputs, inspect, jsx, knowFonts, lay, mark_numbers, marks, meets, paint, press, problems, releaseLayout, same, written } from "./ui.js"
import type { Act, Fonts, Held, Laid, Means, Past, Problem, Sights, Target, View, Box } from "./ui.js"
import { clamp } from "./vec.js"
import type { ScreensState, World } from "./world.js"

/**
 * What someone does with a screen in one frame: how far the mouse went, whether its button went down or up, the wheel, and keys.
 * `raw` has the keys as they are on the keyboard, before rebinding, and `typed` the letters.
 */
export interface Handling { mouse: readonly [number, number]; click: boolean; release?: boolean; wheel: number; keys: readonly string[]; raw?: readonly string[]; typed?: string }

/** What keys do while the mouse is free, apart from those that the game has a use for. */
const KEYS: Readonly<Record<string, "up" | "down" | "left" | "right" | "next" | "enter">> = { w: "up", s: "down", a: "left", d: "right", up: "up", down: "down", left: "left", right: "right", tab: "next", return: "enter", space: "enter", e: "enter" }
/** The same while someone types a text, and keys that change it. */
const TYPING: Readonly<Record<string, "up" | "down" | "next">> = { up: "up", down: "down", tab: "next", return: "next" }
const EDITS = ["back", "delete", "left", "right", "home", "end"] as const
/** What a person has picked and scrolled, out of the state of all screens. */
const heldIn = ({ focus, scroll, hover, grab, lifted, caret }: ScreensState): Held => ({
  focus, scroll, ...(hover == null ? {} : { hover }), ...(grab == null ? {} : { grab }), ...(lifted == null ? {} : { lifted }), ...(caret == null ? {} : { caret }),
})
const holding = (s: ScreensState, held: Held): ScreensState => ({ ...held, scroll: { ...held.scroll }, paused: s.paused, modal: s.modal })
const alike = (a: Held, b: Held): boolean => a === b || (a.scroll === b.scroll || JSON.stringify(a.scroll) === JSON.stringify(b.scroll)) && a.focus === b.focus && (a.hover ?? null) === (b.hover ?? null) && (a.grab ?? null) === (b.grab ?? null) && (a.lifted ?? null) === (b.lifted ?? null) && (a.caret ?? null) === (b.caret ?? null)
/** Seconds between two checks of how the screens look in a test. */
const LOOKS_AGAIN = 2
/** Frames that a line from the engine shows for. */
const NOTED = 180

const noted = (line: string): JSX.Element => jsx("box", {
  style: { position: "absolute", top: 40, left: 0, right: 0, alignItems: "center" } satisfies JSX.Style,
  children: jsx("box", { style: { padding: [10, 22], backgroundColor: "#000000b8" } satisfies JSX.Style, children: jsx("text", { style: { fontSize: 22, color: "#ffffff" } satisfies JSX.Style, children: line }) }),
})

type LargeFont = NonNullable<Fonts["large"]>
type Sizes = Pick<LargeFont["normal"], "em" | "up" | "down" | "gap" | "widths"> & Partial<Pick<LargeFont["normal"], "first" | "second" | "between">>
/** What assets/fonts/fonts.json says about a font: `language` when it has the letters of the one that `name` is. */
interface GameFont { name: string; language?: boolean; normal: Sizes; bold?: Sizes }
/** The fonts of the game are numbered after the engine's own, in the order of the list, as `fonts_of` in pkg/game/fonts.blood reads their files. One without a bold file is as heavy in both. */
function gameFonts(text: string): { large: Record<string, LargeFont>; own: Record<string, LargeFont> } {
  const font = (sizes: Sizes): LargeFont["normal"] => ({ first: {}, second: {}, between: [], ...sizes, number: next++ })
  let next = Math.max(...FAMILIES.flatMap(f => [fonts[f].normal.number, fonts[f].bold.number])) + 1
  const large: Record<string, LargeFont> = {}, own: Record<string, LargeFont> = {}
  for (const { name, language, normal, bold } of JSON.parse(text || "[]") as GameFont[]) {
    const light = font(normal);
    (language ? large : own)[name] = { normal: light, bold: bold ? font(bold) : light }
  }
  return { large, own }
}

/** A problem as `ichor try` and `ichor do screens` tell it. */
interface ToldProblem { why: string; at: string; example: string }
const toldOf = (p: Problem): ToldProblem => ({ why: `${p.element}: ${p.why} (at ${p.at.join(", ")})`, at: `ui/${/\(([^/)]+)/.exec(p.element)?.[1] ?? ""}.tsx`, example: p.change })

/** The letters in texts/ that neither the engine nor the game has a font for. */
export function lettersWithoutFont(files: Files): { why: string; at: string; example: string }[] {
  const { large, own } = gameFonts(host.letters())
  return [...files.texts].flatMap(([name, { all }]) => {
    const has = [...Object.values(own), ...FAMILIES.map(f => fonts[f]), large[name] ?? Object.values(large)[0]].flatMap(f => f ? [f.normal.widths] : [])
    const text = Object.values(all).map(String).join(""), missing = [...new Set(text)].filter(c => c > " " && !has.some(w => w[c.codePointAt(0)!] !== undefined))
    if (!missing.length) return []
    return [{ why: `no font has ${missing.slice(0, 12).join(" ")}${missing.length > 12 ? ` and ${missing.length - 12} more` : ""}`, at: `texts/${name}.ts`, example: "uv run tools/fonts.py GAME, in the folder of the engine, for ja, zh, zh_tw and ko" }]
  })
}

/** The content of a screen that is gone. */
const NOTHING = jsx("box", { children: null })

/** What a mark is over, for the engine: a point, a thing by its number, or someone, who is counted as in `host.hold`. */
function target(w: World, over: string | readonly [number, number, number]): Target {
  if (typeof over !== "string") return [0, ...over]
  const thing = w.numberOf(over)
  if (thing >= 0) return [1, thing, 0, 0]
  if (over === "player") return [2, 1, 0, 0]
  const person = w.person(over)
  return person ? [2, person.slot + 2, 0, 0] : [0, ...w.point(over)]
}

type Retained = { state: World["s"]; key: readonly unknown[]; root: JSX.Element }

export class Screens {
  private readonly files: Files
  private means: Means
  private readonly moves = new Moves()
  /** The cursor is painted after dragged items and never participates in hit testing. */
  private cursorMoves: Moves | null = null
  /** Whether something moved in the last layout, which then needs another one, and the layers of screens that may fade when they go. */
  private moving = false
  private lastModal: string | null = null
  private readonly layers = new Map<string, number>()
  /** The game's own fonts for each language whose letters the engine lacks, and the language that shows. */
  private readonly own = gameFonts(host.letters())
  private language = ""
  private views: View[] = []
  /** Only the last visible view of each screen can be reused. */
  private retained: Map<string, Retained> | undefined
  private backScreen: string | null = null
  /** What each view made last, and what the engine's own layers above the game did. */
  private readonly past = new Map<string, Past>()
  private readonly over: Past = []
  /** Where all is that shows. It is worked out when something asks for it, which each picture does and most ticks of a test do not. */
  private get laid(): Laid | null { if (this.due) this.lay(this.w!); return this.last }
  private last: Laid | null = null
  private due = false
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
    knowFonts(Object.keys(this.own.own))
    this.means = { fonts: { ...fonts, own: this.own.own }, pictures: this.pictures(), find: over => target(this.w!, over), moves: this.moves, size: 1, subtitles: 1, uiScale: files.game.uiScale }
  }

  private pictures(): Means["pictures"] {
    const all = host.pictures()
    picturesThere(all.map(p => p.name))
    return all
  }

  /** Lets time pass for what moves on the screens. */
  pass(seconds: number): void { this.moves.pass(seconds); this.cursorMoves?.pass(seconds) }

  private view<T>(name: string, view: () => T): T {
    let past = this.past.get(name)
    if (!past) this.past.set(name, past = [])
    return again(past, view)
  }

  /** Works out what shows now. */
  update(w: World): void {
    this.w = w
    w.uiTime = this.moves.now
    const event = { world: w.face, player: w.playerFace }, { modal } = w.s.screens
    const source = this.files.game.theme
    const theme = typeof source === "function" ? w.call("theme", source, event) as Means["theme"] : source
    if (theme !== this.means.theme) { this.means = { ...this.means, theme }; this.stale = true }
    let views: View[] = []
    let paused = modal !== null
    if (modal !== this.lastModal) {
      this.lastModal = modal
      if (modal !== null) this.means = { ...this.means, pictures: this.pictures() }
    }
    const film = w.s.cutscene !== null
    const { scale: size, subtitles, language } = ui
    const resized = this.means.size !== size || this.means.subtitles !== subtitles || this.language !== language
    const invalid = resized || this.stale
    let next: Map<string, Retained> | undefined
    for (const [name, def] of this.files.screens) {
      if (modal === null ? def.modal : name !== modal) continue
      // In a cutscene there are only the screens that say so, and these two are for what they are named after.
      if (!def.modal && (name === "captions" ? !film : name === "dialogue" ? !w.s.talk : film && !def.cutscenes)) continue
      if (!def.modal && def.show && w.view(name, () => w.call(`${name}.show`, def.show, event)) !== true) continue
      const key = def.viewKey && w.view(name, () => w.call(`${name}.viewKey`, def.viewKey, event))
      if (key != null && (!Array.isArray(key) || key.some(v => v !== null && typeof v !== "string" && typeof v !== "boolean" && !Number.isFinite(v)))) {
        w.fail(name, new Refusal("viewKey needs an array of strings, finite numbers, booleans or nulls, or null for a live view"))
        continue
      }
      const saved = this.retained?.get(name)
      let root: View["root"] | undefined
      if (saved && key && !invalid && saved.state === w.s &&
          key.length === saved.key.length && key.every((value, i) => Object.is(value, saved.key[i]))) {
        root = saved.root
        next ??= new Map()
        next.set(name, saved)
      } else {
        root = this.view(name, () => w.view(name, () => w.call(`${name}.view`, def.view, event))) as View["root"] | undefined
        // Even identical-looking buttons can close over different game state.
        if (saved || key) this.stale = true
        if (root && key) {
          next ??= new Map()
          next.set(name, { state: w.s, key: key.slice(), root })
        }
      }
      if (!root) continue
      views.push({ name, layer: def.layer ?? (def.modal ? 900 : 0), root })
      if (def.pauses) paused = true
    }
    this.retained = next
    if (modal === null) views.push(...again(this.over, () => overlays(w)))
    if (this.left > 0) {
      if (--this.left === 0) this.stale = true
      else views.push({ name: "note", layer: 1000, root: noted(this.line) })
    }
    if (theme?.screen) {
      const wrap = theme.screen
      views = views.flatMap(v => {
        const root = w.call("theme.screen", () => wrap(v), {}) as JSX.Element | null
        return root ? [{ ...v, root }] : []
      })
    }
    // Exiting screens have no input. A modal screen owns Back even if an overlay is above it.
    let front = -Infinity
    this.backScreen = null
    for (const v of views) if ((modal === null || v.name === modal) && v.layer >= front && this.files.screens.get(v.name)?.back) {
      this.backScreen = v.name
      front = v.layer
    }
    // A screen that went may still fade.
    for (const v of views) this.layers.set(v.name, v.layer)
    for (const name of this.moves.screens()) if (!views.some(v => v.name === name)) views.push({ name, layer: this.layers.get(name) ?? 0, root: NOTHING })
    if (resized) {
      this.language = language
      const { large: all, own } = this.own, large = all[language] ?? Object.values(all)[0]
      this.means = { ...this.means, size, subtitles, fonts: { ...fonts, own, ...(large ? { large } : {}) } }
      this.stale = true
    }
    const held = heldIn(w.s.screens), busy = this.moves.busy
    if (!this.stale && (this.due || this.last && alike(held, this.last.held)) && same(views, this.views)) {
      w.s.screens.paused = paused
      if (!busy && !this.moving) return
      if (!this.due && this.last && this.moves.paintOnly) {
        geometry(this.last.screens, this.moves)
        this.moving = this.changed = true
        return
      }
    }
    this.views = views
    this.stale = false
    this.moving = busy
    w.s.screens = { ...w.s.screens, paused }
    this.due = this.changed = true
    // What moves, and what someone picked, goes on from one layout to the next.
    if (!this.moves.rest || held.focus !== null || held.grab || held.lifted) this.lay(w)
  }
  private lay(w: World): void {
    this.due = false
    const held = heldIn(w.s.screens), { modal } = w.s.screens
    try {
      let all = lay(this.views, ...this.size, this.means, held)
      // The keys begin at the first button of modal screens, and in those of a game at one that says so. A gamepad does on all.
      const { paused } = w.s.screens, chooses = w.s.talk?.chooses === true && !paused
      const begins = all.held.focus === null && (modal !== null || (w.s.pad.by !== "keys" && (paused || chooses || w.s.stage !== "play")))
      const available = all.held.focus === null ? buttons(all) : []
      const first = available.find(b => b.first) ?? (begins ? available.find(b => !chooses || b.path.startsWith("dialogue/")) : undefined)
      if (first) {
        releaseLayout(all)
        all = lay(this.views, ...this.size, this.means, { ...all.held, focus: first.path })
      }
      if (this.last) releaseLayout(this.last)
      w.s.screens = holding(w.s.screens, all.held)
      this.last = { ...all, held: heldIn(w.s.screens) }
    } catch (error) { w.fail("screens", error) }
  }

  handlesBack(): boolean { return this.backScreen !== null }
  /** A visible screen handles Back first, then the game, then the host. */
  escape(w: World): void {
    if (input.capturing !== null) input.capture(null)
    else if (this.backScreen !== null) w.call(`${this.backScreen}.back`, this.files.screens.get(this.backScreen)?.back, {})
    else if (w.s.screens.modal !== null) w.face.closeScreen()
    else if (this.files.game.back) w.call("game.back", this.files.game.back, {})
    else host.release()
    this.update(w)
  }
  /** Whether someone types a text now, which the keys belong to then. */
  types(): boolean { return this.laid !== null && buttons(this.laid).some(b => b.path === this.laid!.held.focus && b.control?.is === "input") }

  hasButtons(): boolean { return this.laid !== null && buttons(this.laid).length > 0 }
  /** Moves the focus, or presses what has it, for a gamepad. */
  go(w: World, go: "up" | "down" | "left" | "right" | "enter"): void {
    this.pointed = false
    this.changed = true
    // The first button gets the focus in a layout made for a gamepad, and the last one may be from before the player took it.
    if (go === "enter" && w.s.screens.focus === null) this.due = true
    if (this.laid) this.act(w, { go })
  }
  /** Puts the pointer somewhere, and clicks there, for a gamepad. Tells whether a button took the click. */
  pointAt(w: World, at: readonly [number, number], click: boolean): boolean {
    this.pointer = [at[0], at[1]]
    this.pointed = this.changed = true
    if (!this.laid) return false
    this.act(w, { point: at })
    if (!click) return false
    const taken = this.meets(at)
    this.act(w, { click: at })
    this.act(w, { let_go: at })
    return taken
  }
  answer(w: World, key: string): void {
    const action = input.capturing
    if (action === null) return
    input.capture(null)
    if (key !== "escape") w.call("input.bind", () => input.bind(action, key), {})
  }
  turnPage(w: World, by: number): void {
    const name = w.s.screens.modal
    if (name !== null) w.call(`${name}.page`, this.files.screens.get(name)?.page, { by })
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
    const [width, height] = this.size
    const at = (this.pointer ??= [width / 2, height / 2])
    if (h.mouse[0] || h.mouse[1]) {
      this.pointed = true
      at[0] = clamp(at[0] + h.mouse[0], 0, width - 1)
      at[1] = clamp(at[1] + h.mouse[1], 0, height - 1)
      if (this.laid) this.act(w, { point: [at[0], at[1]] })
    }
    if (!this.laid) return false
    if (h.wheel) this.act(w, { wheel: h.wheel, at: [at[0], at[1]] })
    if (input.capturing !== null && h.raw?.length) {
      this.answer(w, h.raw[0]!)
      return true
    }
    const taken = h.click && this.meets(at)
    if (h.click) this.act(w, { click: [at[0], at[1]] })
    if (h.release) this.act(w, { let_go: [at[0], at[1]] })
    if (!this.types()) { for (const k of h.keys) { const go = KEYS[k]; if (go) this.act(w, { go }) } return taken }
    if (h.typed) this.act(w, { type: h.typed })
    for (const k of h.raw ?? h.keys) {
      const edit = EDITS.find(e => e === k), go = TYPING[k]
      if (edit) this.act(w, { edit })
      else if (go) this.act(w, { go })
    }
    return taken
  }
  /** Whether a button or another control is at a point of the picture. */
  private meets(at: readonly [number, number]): boolean { return meets(this.laid!, at) }
  private act(w: World, a: Act): void {
    const { held, run, pressed } = press(this.laid!, a)
    if (pressed) this.moves.tap(pressed.path)
    if (held !== this.laid!.held) { w.s.screens = holding(w.s.screens, held); this.update(w) }
    // What a control does can change what shows, so the next act has to meet that.
    if (run) { w.call(run.by.path.split("/")[0]!, run.what, {}); this.update(w) }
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
  /** What a bot names, among all that shows. */
  private named(w: World, text: string): Box {
    this.update(w)
    if (!this.laid) throw new Refusal(`there is no button "${text}", since no screen shows`)
    return find(this.laid, text)
  }
  /** Presses the button with that text, for bots. */
  click(w: World, text: string): void {
    const { path, control } = this.named(w, text), { run } = press({ ...this.laid!, held: { ...this.laid!.held, focus: path } }, { go: "enter" })
    if (run) w.call(text, run.what, {})
    if (control!.is === "input") { w.s.screens = holding(w.s.screens, { ...this.laid!.held, focus: path }); this.update(w) }
  }
  /** Refuses when there is no chosen input that gets what is typed. */
  needInput(w: World): void {
    this.update(w)
    const free = this.isFree(w), all = this.laid ? inputs(this.laid) : []
    if (free && this.types()) return
    if (!all.length) throw new Refusal("no screen with an input shows, so there is nothing to type into", { example: "screens" })
    if (!free) throw new Refusal("the keys belong to the player while the world goes on, and to an input only while a screen with pauses: true shows", { example: "pauses: true" })
    const names = all.map(b => b.name ?? b.path)
    throw new Refusal("no input is chosen that gets the text", { valid: names, example: `click ${JSON.stringify(names[0])}` })
  }
  /** Gives a control another value, for bots. */
  set(w: World, name: string, value: number | boolean | string): void {
    const c = this.named(w, name).control!
    const no = (what: string, example: unknown): Refusal => new Refusal(`"${name}" ${what}, and not ${JSON.stringify(value)}`, { example: `bot.set(${JSON.stringify(name)}, ${JSON.stringify(example)})` })
    switch (c.is) {
      case "slider": if (typeof value !== "number" || value < c.from || value > c.to) throw no(`is a slider that goes from ${c.from} to ${c.to}`, c.from); return void w.call(name, () => { c.set(value) }, {})
      case "switch": if (typeof value !== "boolean") throw no("is a switch that is true or false", !c.on); return void w.call(name, () => { c.set(value) }, {})
      case "choice": if (!c.of.includes(value)) throw unknown(`value of "${name}"`, String(value), c.of.map(String)); return void w.call(name, () => { c.set(value) }, {})
      case "input": if (typeof value !== "string" || [...value].length > c.most) throw no(`takes a text of at most ${c.most} letters`, c.value); return void w.call(name, () => { c.set(value) }, {})
      default: throw new Refusal(`"${name}" is a ${c.is}, which has no value`, { example: c.is === "button" ? `bot.click(${JSON.stringify(name)})` : "bot.drag(from, to)" })
    }
  }
  /** Drags what is in a slot to another one, for bots. */
  drag(w: World, from: string, to: string): void {
    const [a, b] = [this.named(w, from).control!, this.named(w, to).control!]
    for (const [name, c] of [[from, a], [to, b]] as const) if (c.is !== "slot") throw new Refusal(`"${name}" is a ${c.is}, and only what is in a <slot> can be dragged`)
    if (a.is !== "slot" || b.is !== "slot") return
    if (!a.holds) throw new Refusal(`there is nothing in the slot "${from}"`)
    w.call(to, () => { b.drop(a.id) }, {})
  }

  /** Shows a line at the top of the picture for a while. */
  note(line: string): void { this.line = line; this.left = line ? NOTED : 0; this.stale = true }

  /** The picture of the screens, with the mouse when it is free. */
  picture(free: boolean): number[] {
    this.changed = false
    const out = this.laid && this.views.length ? paint(this.laid, free ? this.pointer : null) : [...this.size]
    if (!free) { this.pointer = null; this.pointed = false; this.cursorMoves = null }
    const p = this.w?.s.pointer
    const cursor = this.means.theme?.cursor
    if (!free || cursor === false || (!p && (!this.pointer || !this.pointed))) return this.views.length ? out : []
    const [x, y] = this.pointer ?? [this.size[0] / 2, this.size[1] / 2]
    // It is larger where a click does something or a pinch takes hold, and full while it holds a cloth.
    const holds = this.w?.s.grips.some(g => g.by === "pointer"), over = p?.over
    const active = !!over && (over === this.w!.s.player.target || !!this.w!.thing(over)?.cloth)
    if (cursor && this.laid) {
      const { width, height, scale, held } = this.laid, at = controlAt(this.laid, [x, y])
      try {
        const child = cursor({ x: x / scale, y: y / scale, width: width / scale, height: height / scale, time: this.moves.now,
          interactive: !!at || active, holding: !!holds || held.grab != null, dragging: held.lifted != null, control: at?.name ?? at?.path ?? null })
        const root = jsx("box", { style: { position: "absolute", left: x / scale, top: y / scale, width: 0, height: 0 }, children: child })
        const layer = lay([{ name: "@cursor", layer: 0, root }], width, height, { ...this.means, moves: this.cursorMoves ??= new Moves(), theme: undefined })
        const records = paint(layer).slice(2)
        releaseLayout(layer)
        return records.length ? out.concat(records) : this.views.length ? out : []
      } catch (error) { this.w!.fail("theme.cursor", error); return out }
    }
    const r = Math.max(this.size[1] / 150, 4) * (!holds && active ? 1.6 : 1)
    return [...out, 1, Math.round(x - r), Math.round(y - r), Math.round(r * 2), Math.round(r * 2), Math.round(r), Math.max(Math.round(r / 4), 1), 0xffffffff, holds ? 0xffffffff : 0x000000c0]
  }

  /** The screens as text, and what is wrong with them. */
  told(w: World): { screens: string; problems: ToldProblem[] } {
    this.stale = true
    this.update(w)
    return { screens: this.laid ? inspect(this.laid, this.sights(w)) : "", problems: this.wrong(w).map(toldOf) }
  }
  private wrong(w: World): Problem[] {
    // What is behind a modal screen waits.
    const { modal } = w.s.screens
    return problems(modal === null ? this.views : this.views.filter(v => v.name === modal), this.means, heldIn(w.s.screens))
  }
  /** Looks at the screens in a test: those that were not there yet, and the others now and then. */
  check(w: World): ToldProblem[] {
    const key = this.views.map(v => v.name).join(" ")
    const last = this.checked.get(key)
    if (!key || (last !== undefined && w.s.time - last < LOOKS_AGAIN)) return []
    this.checked.set(key, w.s.time)
    // What fades in or out is hard to read for a moment. Only what is as faint the next time stays that way.
    const all = this.wrong(w).map(p => ({ faint: p.faint, told: toldOf(p) })), before = this.faint
    this.faint = new Set(all.filter(p => p.faint).map(p => p.told.why))
    return all.filter(p => !p.faint || before.has(p.told.why)).map(p => p.told)
  }
  private faint: ReadonlySet<string> = new Set()
}
