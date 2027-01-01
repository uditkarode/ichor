/**
 * The screens of a game: elements become boxes that have a place, boxes become numbers that the engine draws, and buttons get
 * pressed. What a person has picked and scrolled is a `Held`, which the caller keeps in the state of the world.
 *
 * By default boxes use pixels of a screen 1080 high. A game can supply its own scale.
 */
import { Moves, nativeUI, isFrames, easings } from "./moving.js"
import { Refusal, unknown } from "./refusal.js"
import type { ChoiceState, ControlPoint, SliderState, Theme, WidgetState } from "ichor"

// ---------------------------------------------------------------------------------------------------------------------
// What the caller gives

/** The letters of a font, in units of which `em` make up the size of a text. */
export interface Font {
  /** What the engine calls it. */
  readonly number: number
  readonly em: number
  readonly up: number
  readonly down: number
  readonly gap: number
  readonly widths: Readonly<Record<number, number>>
  /** Which row and which column of `between` tells how a character moves the next one. */
  readonly first: Readonly<Record<number, number>>
  readonly second: Readonly<Record<number, number>>
  readonly between: readonly (readonly number[])[]
}
type Family = "sans" | "serif" | "mono"
export const FAMILIES: readonly Family[] = ["sans", "serif", "mono"]
type Weight = "normal" | "bold"
/** `large` has the letters of Japanese, Chinese or Korean that a game uses, and `own` the fonts that it brings, by their names. */
export type Fonts = Readonly<Record<Family, Readonly<Record<Weight, Font>>>> & { readonly large?: Readonly<Record<Weight, Font>>; readonly own?: Readonly<Record<string, Readonly<Record<Weight, Font>>>> }
/** The names that `fontFamily` can have. */
let families: readonly string[] = FAMILIES
export function knowFonts(own: readonly string[]): void { families = [...new Set([...FAMILIES, ...own])] }
/** The font of a look. One of the game that is called sans, serif or mono takes the place of the engine's. */
const font_of = (l: Look, fonts: Fonts): Font => (fonts.own?.[l.family] ?? fonts[l.family as Family])[l.weight]
/** A PNG file in assets/, by its name there. The engine counts them in this order. */
export interface Picture { readonly name: string; readonly width: number; readonly height: number }
export interface Means {
  readonly fonts: Fonts
  readonly pictures: readonly Picture[]
  /** What a <mark> is over, as the numbers that Stage.place_of in pkg/game/marks.blood reads: a name, or a point of the world. */
  readonly find?: (over: string | Point) => Target
  /** How large the player wants all screens and what people say, where 1 is as the game has it. */
  readonly size?: number
  readonly subtitles?: number
  /** What is on its way from one look to the next. */
  readonly moves?: Moves
  readonly theme?: Theme | undefined
  readonly uiScale?: ((width: number, height: number) => number) | undefined
}
/** What a layout knows beside that. */
interface Now extends Means { readonly held: Held; readonly decoration?: boolean; /** Whether what is made here is gone already and only fades. */ readonly dead?: boolean }
type Point = readonly [x: number, y: number, z: number]
export type Target = readonly [kind: number, a: number, b: number, c: number]
/** A screen that shows, with what its `view` returned. */
export interface View { readonly name: string; readonly layer: number; readonly root: JSX.Element }
/** What a person has picked and scrolled, by the paths of the boxes. */
export type Held = {
  /** The button or another control that has the focus. */
  readonly focus: string | null
  readonly scroll: { readonly [path: string]: number }
  /** What the mouse is on that has a `tip` or `whileHover`. */
  readonly hover?: string | null
  /** The slider, slot or custom control that captured the pointer. */
  readonly grab?: string | null
  /** The slot whose content is on its way to another one. */
  readonly lifted?: string | null
  /** How many letters of the input with the focus are before the next one that is typed, or null for all. */
  readonly caret?: number | null
}
export const UNTOUCHED: Held = { focus: null, scroll: {} }

// ---------------------------------------------------------------------------------------------------------------------
// Elements

type Tag = keyof JSX.IntrinsicElements
interface Props { readonly [name: string]: unknown; readonly style?: JSX.Style; readonly name?: string; readonly children?: JSX.Child }
interface Made extends JSX.Element { readonly tag: Tag | "fragment"; readonly key: string | null; readonly props: Props }

const TAKES: Readonly<Record<Tag, readonly string[]>> = {
  control: ["children", "onPointer", "onAction", "directions", "onWheel"],
  box: ["children"], text: ["children", "subtitles"], image: ["src", "cut", "tint"], button: ["press", "children"], list: ["children", "scrollbar"], bar: ["value", "skin"],
  mark: ["over", "up", "out_of_view", "behind_walls", "children"], arrow: [],
  slider: ["value", "set", "from", "to", "step", "fractionAt"], switch: ["on", "set"], choice: ["value", "of", "set", "say", "indexAt"], tabs: ["value", "of", "set", "say"],
  input: ["value", "set", "most", "hint"], grid: ["columns", "children"], slot: ["id", "drop", "press", "children"],
}
const ANIMATIONS = ["initial", "animate", "exit", "whileFocus", "whileHover", "whileTap"]
const SHARED = ["style", "key", "name", "tip", "pointerEvents", "variants", "transition", ...ANIMATIONS]
/** What can have the focus. */
const CONTROLS = ["button", "slider", "switch", "choice", "input", "slot", "control"] as const
const isControl = (tag: string): tag is typeof CONTROLS[number] => (CONTROLS as readonly string[]).includes(tag)
const WIDGET = ["skin", "focusRing", "focused", "first", "disabled", "hitTest"]
const RENDERERS = new Set(["skin", "scrollbar", "fractionAt", "indexAt"])
const LIVE_PROPS = new Set([...RENDERERS, "say", "onPointer", "onAction", "onWheel", "hitTest"])
const EXAMPLES: Readonly<Record<Tag, string>> = {
  control: `<control onAction={key => world.log(key)}>Custom</control>`,
  box: `<box style={{ padding: 16, gap: 8 }}>...</box>`, text: `<text style={{ fontSize: 24 }}>Hello</text>`, image: `<image src="map.png" />`,
  button: `<button press={() => world.restart()}>Again</button>`, list: `<list style={{ height: 400 }}>...</list>`, bar: `<bar value={0.5} />`,
  mark: `<mark over="guard" out_of_view="edge"><text>Guard</text></mark>`, arrow: `<mark over="guard"><arrow /></mark>`,
  slider: `<slider value={world.state.heat} set={v => { world.state.heat = v }} />`, switch: `<switch on={world.state.lamp} set={on => { world.state.lamp = on }} />`,
  choice: `<choice value={world.state.level} of={["easy", "hard"]} set={v => { world.state.level = v }} />`, tabs: `<tabs value={world.state.page} of={["map", "notes"]} set={v => { world.state.page = v }} />`,
  input: `<input value={world.state.name} set={t => { world.state.name = t }} most={12} />`, grid: `<grid columns={4} style={{ gap: 8 }}>...</grid>`,
  slot: `<slot id="bag.0" drop={from => { move(from, "bag.0") }}>{item && <image src="key.png" />}</slot>`,
}

type Rule = readonly string[] | "family" | "length" | "number" | "share" | "size" | "place" | "inside" | "around" | "color" | "style" | "polygon" | "gradient" | "characters" | "shadow" | "shader" | "image"
const ALIGNS = ["stretch", "flex-start", "center", "flex-end"]
const STYLE: Readonly<Record<keyof JSX.Style, Rule>> = {
  x: "number", y: "number", scale: "number", scaleX: "number", scaleY: "number", rotate: "number", skewX: "number", skewY: "number", originX: "number", originY: "number",
  clipPath: "polygon", maskImage: "image", gradient: "gradient", textStrokeWidth: "length", textStrokeColor: "color", textShadow: "shadow", characters: "characters", characterProgress: "share",
  mixBlendMode: ["normal", "plus-lighter", "multiply", "screen"], blur: "length", halftone: "length", distortion: "number", shaderPhase: "number", shader: "shader",
  display: ["flex", "none"], flexDirection: ["row", "column"], flexWrap: ["nowrap", "wrap"],
  justifyContent: ["flex-start", "center", "flex-end", "space-between", "space-around", "space-evenly"], alignItems: ALIGNS, alignSelf: ALIGNS,
  flex: "length", flexGrow: "length", flexShrink: "length", gap: "length", position: ["relative", "absolute"],
  left: "place", right: "place", top: "place", bottom: "place", width: "size", height: "size", minWidth: "size", minHeight: "size", maxWidth: "size", maxHeight: "size",
  padding: "inside", margin: "around", backgroundColor: "color", borderColor: "color", borderWidth: "length", borderRadius: "length", opacity: "share",
  color: "color", fontSize: "length", fontWeight: ["normal", "bold"], fontFamily: "family", letterSpacing: "number", lineHeight: "length",
  textAlign: ["left", "center", "right"], transition: "length", enter: "style", leave: "style",
}

const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v)
const percent = (v: unknown): boolean => typeof v === "string" && /^-?\d+(\.\d+)?%$/.test(v)

/** What a style has to be, when `v` is not that. */
function wrong(rule: Rule, v: unknown): string | null {
  switch (rule) {
    case "polygon": return polygon(v) ? null : "a polygon of 3 to 128 [x, y] points"
    case "image": return typeof v === "string" ? null : "a PNG file"
    case "gradient": return Array.isArray(v) && (v.length === 2 || v.length === 3 && finite(v[2])) && useColor(v[0]) && useColor(v[1]) ? null : "[fromColor, toColor, degrees?]"
    case "characters": return record(v) && Object.values(v).every(finite) && ["opacity", "stagger"].every(k => !(k in v) || !wrong("share", v[k])) ? null : "a character pose with numeric values and stagger from 0 to 1"
    case "shadow": return record(v) && finite(v["x"]) && finite(v["y"]) && useColor(v["color"]) ? null : "{ x, y, color }"
    case "shader": return Array.isArray(v) && v.length <= 16 && v.every(a => Array.isArray(a) && a.length === 4 && ops.includes(a[0]) && regs.includes(a[1]) && register(a[2]) && register(a[3])) ? null : "up to 16 UIShader instructions"
    case "length": return finite(v) && v >= 0 ? null : "a number that is not below 0"
    case "number": return finite(v) ? null : "a number"
    case "share": return finite(v) && v >= 0 && v <= 1 ? null : "a number from 0 to 1"
    case "size": return finite(v) && v >= 0 || percent(v) && parseFloat(v as string) >= 0 ? null : `a number of pixels, or a text such as "50%", and not below 0`
    case "place": return finite(v) || percent(v) ? null : `a number of pixels, or a text such as "50%"`
    case "inside": case "around": {
      const all: unknown[] = Array.isArray(v) ? v : [v]
      return (all.length === 1 && !Array.isArray(v) || all.length === 2 || all.length === 4) && all.every(x => finite(x) && (rule === "around" || x >= 0))
        ? null : `a number, [top and bottom, left and right], or [top, right, bottom, left]${rule === "inside" ? ", and not below 0" : ""}`
    }
    case "color": return typeof v === "string" && /^#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(v) ? null : `a color such as "#ffcc00", or "#ffcc0080" for half of it`
    case "family": return families.includes(v as string) ? null : `one of ${families.map(x => `"${x}"`).join(", ")}, and tools/fonts.py makes others for a game`
    case "style": return v !== null && typeof v === "object" ? null : "a style, such as { opacity: 0 }"
    default: return rule.includes(v as string) ? null : `one of ${rule.map(x => `"${x}"`).join(", ")}`
  }
}

const polygon = (v: unknown): boolean => Array.isArray(v) && v.length >= 3 && v.length <= 128 && v.every(p => Array.isArray(p) && p.length === 2 && p.every(finite))
const ops = ["add", "sub", "mul", "min", "max", "sin", "step", "fract"]
const regs = ["r", "g", "b", "a", "u", "v", "phase", "temp"]
const register = (v: unknown): boolean => finite(v) || regs.includes(String(v))
const useColor = (v: unknown): boolean => !wrong("color", v)
const record = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === "object" && !Array.isArray(v)
const time = (v: unknown): boolean => finite(v) && v >= 0
const delay = (v: unknown): boolean => finite(v) || record(v) && time(v["step"]) && finite(v["startDelay"]) && (finite(v["from"]) || ["first","last","center"].includes(String(v["from"])))
function checkTime(v: unknown): void {
  if (!record(v)) throw new Refusal("transition needs an object, such as { duration: 0.2 }")
  for (const [k, x] of Object.entries(v)) {
    if (x === undefined) continue
    if (k === "default" || Object.hasOwn(STYLE, k) && k !== "transition") { checkTime(x); continue }
    if (k === "ease" ? typeof x === "string" && easings.includes(x) && x !== "custom" || Array.isArray(x) && x.length === 4 && x.every(finite) && !wrong("share", x[0]) && !wrong("share", x[2])
      : k === "type" ? x === "spring" || x === "tween"
      : k === "delay" || k === "delayChildren" ? delay(x)
      : k === "repeat" ? x === Infinity || time(x) && Number.isInteger(x)
      : k === "repeatType" ? x === "loop" || x === "reverse" || x === "mirror"
      : k === "times" ? Array.isArray(x) && x[0] === 0 && x.at(-1) === 1 && x.every((n, i) => finite(n) && (!i || n > x[i-1]))
      : k === "velocity" ? finite(x)
      : k === "stiffness" || k === "mass" ? finite(x) && x > 0
      : ["duration", "staggerChildren", "repeatDelay", "damping"].includes(k) && time(x)) continue
    throw new Refusal(`invalid transition.${k}: ${JSON.stringify(x)}`, { example: 'transition={{ type: "spring", stiffness: 240, damping: 20 }}' })
  }
}
function checkTarget(tag: Tag, v: unknown): void {
  if (!record(v)) throw new Refusal(`<${tag}> needs an animation target`)
  for (const [k, x] of Object.entries(v)) {
    if (k === "transition") { checkTime(x); continue }
    if (isFrames(k, x)) {
      if (x.length < 2 || x.slice(1).includes(null)) throw new Refusal(`${k} needs at least two keyframes, only the first may be null`)
      for (const f of x) if (f !== null) check_style(tag, { [k]: f })
    } else check_style(tag, { [k]: x })
  }
}

function check(tag: Tag, props: Props): void {
  const widget = isControl(tag) || tag === "tabs"
  for (const name in props) {
    if (!SHARED.includes(name) && !TAKES[tag].includes(name) && !(widget && WIDGET.includes(name))) throw new Refusal(`<${tag}> does not take "${name}"`, { valid: [...TAKES[tag], ...SHARED, ...(widget ? WIDGET : [])], example: EXAMPLES[tag] })
    if (LIVE_PROPS.has(name) && props[name] !== undefined && typeof props[name] !== "function" && !(props[name] === false && RENDERERS.has(name))) throw new Refusal(`${name} of <${tag}> needs a function`)
  }
  check_style(tag, props.style)
  if (props["transition"] !== undefined) checkTime(props["transition"])
  if (props["variants"]) for (const v of Object.values(props["variants"])) checkTarget(tag, v)
  for (const k of ANIMATIONS) {
    const v = props[k]
    if (v !== undefined && typeof v !== "string" && !(v === false && k === "initial")) checkTarget(tag, v)
  }
  if (props["focused"] !== undefined) check_style(tag, props["focused"] as JSX.Style)
  if (tag === "button" && typeof props["press"] !== "function") throw new Refusal("a <button> needs `press`, a function that runs when it is pressed", { example: EXAMPLES.button })
  if (tag in NEEDS) for (const [name, is, what] of NEEDS[tag]!) if (!is(props[name])) throw new Refusal(`a <${tag}> needs \`${name}\`, ${what}, and got ${typeof props[name] === "function" ? "a function" : JSON.stringify(props[name]) ?? "none"}`, { example: EXAMPLES[tag] })
  if (tag === "choice" || tag === "tabs") { const of = props["of"] as readonly unknown[]; if (!of.includes(props["value"])) throw new Refusal(`the value of a <${tag}> is ${JSON.stringify(props["value"]) ?? "none"}, and that is not in \`of\``, { valid: of.map(String), example: EXAMPLES[tag] }) }
  if (tag === "bar" && !finite(props["value"])) throw new Refusal(`the value of a <bar> is ${String(props["value"])}, and has to be a number from 0 to 1`, { example: EXAMPLES.bar })
  if (tag === "mark") check_mark(props)
}

const is_function = (v: unknown): boolean => typeof v === "function"
/** What the controls can't do without: the name, whether something is that, and what it is in words. */
const NEEDS: { readonly [tag: string]: readonly (readonly [name: string, is: (v: unknown) => boolean, what: string])[] } = {
  slider: [["value", finite, "a number"], ["set", is_function, "a function that gets the new number"]],
  switch: [["on", v => typeof v === "boolean", "true or false"], ["set", is_function, "a function that gets true or false"]],
  choice: [["of", v => Array.isArray(v) && v.length > 0, "a list of what there is to choose from"], ["set", is_function, "a function that gets the one that is chosen"]],
  tabs: [["of", v => Array.isArray(v) && v.length > 0, "a list of what there is to choose from"], ["set", is_function, "a function that gets the one that is chosen"]],
  input: [["value", v => typeof v === "string", "a text"], ["set", is_function, "a function that gets the new text"]],
  grid: [["columns", v => Number.isInteger(v) && v as number > 0, "a whole number"]],
  slot: [["id", v => typeof v === "string", "a name of its own, which `drop` of other slots gets"], ["drop", is_function, "a function that gets the `id` of the slot that something comes from"]],
}

function check_style(tag: Tag, style: JSX.Style = {}): void {
  for (const name in style) {
    const rule = STYLE[name as keyof JSX.Style], v = style[name as keyof JSX.Style]
    if (rule === undefined) throw unknown("style", name, Object.keys(STYLE))
    if (v === undefined) continue
    const should = wrong(rule, v)
    if (should) throw new Refusal(`${name} of <${tag}> is ${JSON.stringify(v) ?? String(v)}, and has to be ${should}`, Array.isArray(rule) ? { valid: rule } : {})
    if (rule === "style") check_style(tag, v as JSX.Style)
  }
}

const PLACES = ["position", "left", "right", "top", "bottom"] as const
const CHOICES = { out_of_view: ["hide", "edge"], behind_walls: ["show", "hide"] } as const

function check_mark(props: Props): void {
  const { over, up } = props, more = { example: EXAMPLES.mark }
  const is_point = Array.isArray(over) && over.length === 3 && over.every(finite)
  if (!is_point && typeof over !== "string" && typeof (over as { name?: unknown } | null | undefined)?.name !== "string") throw new Refusal(`a <mark> needs \`over\`, a thing, a character, a spot or a point of the world, and got ${JSON.stringify(over) ?? "none"}`, more)
  if (up !== undefined && !finite(up)) throw new Refusal(`up of <mark> is ${String(up)}, and has to be a number of meters`, more)
  for (const [name, valid] of Object.entries(CHOICES)) {
    const v = props[name]
    if (v !== undefined && !(valid as readonly unknown[]).includes(v)) throw new Refusal(`${name} of <mark> is ${JSON.stringify(v)}, and has to be ${valid.map(x => `"${x}"`).join(" or ")}`, { valid })
  }
  for (const name of PLACES) if (props.style?.[name] !== undefined) throw new Refusal(`a <mark> goes to what it is over, so its style can't have ${name}`, { example: `<mark over="guard" up={0.3}>...</mark>` })
}
/** The same mark with the name of what it is over, by which two of them can be compared. */
const named = (props: Props): Props => { const { over } = props; return typeof over === "string" || Array.isArray(over) ? props : { ...props, over: (over as { name: string }).name } }

/** An element, with how many props it has and how many parts its style has. */
interface Kept { readonly made: Made; readonly props: number; readonly parts: number }
/** The elements that a view made when it ran last, in the order in which it made them. */
export type Past = Kept[]
let past: Past | null = null, count = 0

/** Runs a view. What it makes as it did the last time is the same element again, so nobody has to check it or look for changes in it. */
export function again<T>(last: Past, view: () => T): T {
  past = last
  count = 0
  try { return view() } finally { past = null }
}

const size_of = (o: object = {}): number => { let n = 0; for (const _ in o) n++; return n }
/** Whether an object has the same parts as one from before that had `size` of them. `same` compares those that are not identical. */
function is_same(now: object, before: object, size: number, same: (a: unknown, b: unknown, name: string) => boolean): boolean {
  for (const name in now) {
    const a = (now as Props)[name], b = (before as Props)[name]
    if (a === b ? a === undefined && !(name in before) : !same(a, b, name)) return false
    size--
  }
  return size === 0
}
const same_children = (a: unknown, b: unknown): boolean => {
  if (a === b) return true
  if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false
  for (let i = 0; i < a.length; i++) if (!same_children(a[i], b[i])) return false
  return true
}
/** Whether an element would be the one that was kept. It is not when a function was made anew, since that may know something else. */
const is_kept = (k: Kept, props: Props): boolean => is_same(props, k.made.props, k.props, (a, b, name) =>
  name === "children" ? same_children(a, b) : name === "style" && is_same(a as object, b as object ?? {}, k.parts, equal))

export const Fragment: unique symbol = Symbol("fragment")

export function jsx(tag: unknown, props: unknown, key?: string): JSX.Element {
  const given = props as Props
  if (typeof tag === "function") {
    const made = (tag as (props: Props) => Made)(given)
    return key === undefined || !made || made.key !== null ? made : { ...made, key } as Made
  }
  if (tag !== Fragment && (typeof tag !== "string" || !(tag in TAKES))) throw unknown("element", String(tag), Object.keys(TAKES), { example: EXAMPLES.box })
  const own = key === undefined ? null : String(key), name = tag === Fragment ? "fragment" : tag as Tag
  if (name === "grid" || name === "tabs") {
    check(name, given)
    return { tag: "box", key: own, props: name === "grid" ? rows_of(given) : tabs_of(given) } as Made
  }
  const at = count++, last = past?.[at]
  if (last && last.made.tag === name && last.made.key === own && is_kept(last, given)) return last.made
  if (name !== "fragment") check(name, given)
  const made = { tag: name, key: own, props: name === "mark" ? named(given) : given } as Made
  if (past) past[at] = { made, props: size_of(given), parts: size_of(given.style) }
  return made
}
export const jsxs = jsx
export const motion = Object.fromEntries(Object.keys(TAKES).map(tag => [tag, (props: Props) => jsx(tag, props)]))
export function stagger(step: number, options: Partial<JSX.Stagger> = {}): JSX.Stagger {
  return { step, from: options.from ?? "first", startDelay: options.startDelay ?? 0 }
}

const box = (style: JSX.Style, ...children: JSX.Child[]): JSX.Element => jsx("box", { style, children })
/** The children of an element one by one, without those that show nothing. */
const listed = (c: JSX.Child): JSX.Child[] => Array.isArray(c) ? (c as readonly JSX.Child[]).flatMap(listed) : c === null || c === undefined || typeof c === "boolean" ? [] : (c as Made).tag === "fragment" ? listed((c as Made).props.children) : [c]

/** A grid is a box with a row for each so many children. */
function rows_of(p: Props): Props {
  const columns = p["columns"] as number, all = listed(p.children), rows: JSX.Element[] = []
  for (let i = 0; i < all.length; i += columns) rows.push(box({ flexDirection: "row", ...(p.style?.gap === undefined ? {} : { gap: p.style.gap }) }, ...all.slice(i, i + columns)))
  const { columns: _, ...rest } = p as Props & { columns: unknown }
  return { ...rest, children: rows }
}

const said = (p: Props, v: unknown): string => typeof p["say"] === "function" ? (p["say"] as (v: unknown) => string)(v) : words_of(String(v))
/** A name as someone would read it. */
const words_of = (name: string): string => { const t = name.replace(/_/g, " "); return t.charAt(0).toUpperCase() + t.slice(1) }

/** Tabs are a button for each value, with a line below the one that counts. */
function tabs_of(p: Props): Props {
  const set = p["set"] as (v: unknown) => void, color = p.style?.color ?? LOOK.color
  const { value, of, say: _, set: __, skin, focusRing, focused, first, disabled, hitTest, ...rest } = p
  const values = of as readonly string[], labels = values.map(v => said(p, v))
  const all = values.map((v, index): Made => {
    const selected = v === value, label = labels[index]!
    const tab = { value: v, of: values, labels, label, index, selected }
    return { tag: "button", key: String(v), props: {
      press: () => { set(v) }, name: String(v), tab, skin, focusRing, focused, disabled, hitTest, first: first && selected,
      style: { position: "relative", padding: [8, 0], borderRadius: 0, opacity: selected ? 1 : 0.6 },
      children: [jsx("text", { children: label }), box({ position: "absolute", left: 0, right: 0, bottom: 0, height: 2, backgroundColor: selected ? color : "#00000000" })],
    } }
  })
  return { ...rest, style: { flexDirection: "row", gap: 28, ...p.style }, children: all }
}

/** What someone can do with something that has the focus. */
type Control =
  | { readonly is: "control"; readonly handlers: JSX.Control }
  | { readonly is: "button"; readonly press: () => void }
  | { readonly is: "slider"; readonly value: number; readonly from: number; readonly to: number; readonly step: number; readonly set: (v: number) => void }
  | { readonly is: "switch"; readonly on: boolean; readonly set: (on: boolean) => void }
  | { readonly is: "choice"; readonly value: unknown; readonly of: readonly unknown[]; readonly set: (v: unknown) => void }
  | { readonly is: "input"; readonly value: string; readonly most: number; readonly set: (text: string) => void }
  | { readonly is: "slot"; readonly id: string; readonly children: JSX.Child; readonly holds: boolean; readonly drop: (from: string) => void; readonly press: (() => void) | null }

/** Letters that an input takes when it does not say. */
const MOST = 60
function control_of(tag: Tag, p: Props): Control | null {
  switch (tag) {
    case "control": return { is: tag, handlers: p as JSX.Control }
    case "button": return { is: tag, press: p["press"] as () => void }
    case "slider": {
      const from = Number(p["from"] ?? 0), to = Number(p["to"] ?? 1)
      return { is: tag, from, to, step: Number(p["step"] ?? (to - from) / 20), value: Math.max(Math.min(from, to), Math.min(Math.max(from, to), p["value"] as number)), set: p["set"] as (v: number) => void }
    }
    case "switch": return { is: tag, on: p["on"] as boolean, set: p["set"] as (on: boolean) => void }
    case "choice": return { is: tag, value: p["value"], of: p["of"] as readonly unknown[], set: p["set"] as (v: unknown) => void }
    case "input": return { is: tag, value: p["value"] as string, most: Number(p["most"] ?? MOST), set: p["set"] as (text: string) => void }
    case "slot": return { is: tag, id: p["id"] as string, children: p.children, holds: listed(p.children).length > 0, drop: p["drop"] as (from: string) => void, press: (p["press"] as (() => void) | undefined) ?? null }
    default: return null
  }
}

/** The style that a control has where the game says nothing else. */
const USUAL: { readonly [tag: string]: JSX.Style } = {
  button: { justifyContent: "center", alignItems: "center", textAlign: "center" },
  slider: { width: 240, height: 32, padding: [0, 10], justifyContent: "center" },
  switch: { width: 56, height: 30, borderRadius: 15, borderWidth: 2, padding: 4 },
  choice: { width: 240, flexDirection: "row", justifyContent: "space-between", alignItems: "center", padding: [4, 8] },
  input: { width: 320, flexDirection: "row", alignItems: "center", padding: [8, 12], borderWidth: 2, borderRadius: 4 },
  slot: { width: 72, height: 72, justifyContent: "center", alignItems: "center", borderRadius: 6, backgroundColor: "#ffffff1c" },
}
/** A choice of more than this has no dots that show which one it is at. */
const MOST_DOTS = 12
/** What stands on what is switched on, and what a control is made of. */
const DARK: Color = "#14171c"

/** Resolve the skin before layout. No new control is inserted, so its path, focus, capture and key bindings stay intact. */
function themed(c: Made, path: string, how: Now): Made {
  const tag = c.tag as Tag, p = c.props, theme = how.theme
  const kind = p["tab"] ? "tab" : tag
  const skin = p["skin"] ?? (kind === "tab" || kind === "bar" || isControl(kind) ? theme?.[kind] : undefined)
  if (!skin && !theme?.style) return c
  const style: JSX.Style = skin ? { position: "relative", ...(p["tab"] ? {} : p.style) } : p.style ?? {}
  const patch = theme?.style?.(widget(tag, path, p, style, how))
  if (patch) check_style(tag, patch as JSX.Style)
  if (!skin && !patch) return c
  // A themed focus color also wins over the colors supplied by a menu's focused prop.
  const focused = patch && p["focused"] ? { ...p["focused"] as JSX.Style, ...patch } : p["focused"]
  return { ...c, props: { ...p, skin, focused, style: patch ? { ...style, ...patch } as JSX.Style : style } }
}

function widget(tag: Tag, path: string, p: Props, style: JSX.Style, how: Now): WidgetState {
  const disabled = p["disabled"] === true
  const held = how.dead || disabled ? UNTOUCHED : how.held
  return {
    tag, path, name: p.name ?? (tag === "slot" ? String(p["id"]) : null), style, children: p.children,
    disabled, focused: held.focus === path, hovered: held.hover === path || !!held.hover?.startsWith(path + "/"), pressed: !how.dead && !disabled && !!how.moves?.pressed(path),
    grabbed: held.grab === path, lifted: held.lifted === path,
  }
}

/** The same resolved values drive the drawing and the optional pointer mapping. */
function contents(b: Box, p: Props, how: Now): JSX.Child {
  const { tag, path } = b, theme = how.theme, skin = p["skin"]
  if (!skin && tag !== "slider" && tag !== "choice" && tag !== "input" && tag !== "switch") return p.children
  const standard = (): JSX.Child => parts_of(tag, p, b.look, how.held.focus === path && !how.dead && !p["disabled"], how.held.caret ?? null)
  const fractionAt = tag === "slider" && ((p["fractionAt"] as Theme["sliderAt"] | false) ?? (skin === false ? undefined : theme?.sliderAt))
  const indexAt = tag === "choice" && ((p["indexAt"] as Theme["choiceAt"] | false) ?? (skin === false ? undefined : theme?.choiceAt))
  if (!skin && !fractionAt && !indexAt) return standard()
  const state = widget(tag, path, p, b.style, how)
  const render = <T extends WidgetState>(data: T): JSX.Child => skin ? (skin as (s: T) => JSX.Child)(data) : standard()
  switch (tag) {
    case "slider": {
      const { value, from, to, step } = (b.control ?? control_of(tag, p)) as Control & { is: "slider" }
      const s: SliderState = { ...state, value, from, to, step, fraction: to === from ? 0 : (value - from) / (to - from) }
      if (fractionAt) b.point = point => fractionAt({ ...s, ...point })
      return render(s)
    }
    case "choice": {
      const value = String(p["value"]), of = p["of"] as readonly string[], index = of.indexOf(value), labels = of.map(v => said(p, v))
      const s: ChoiceState = { ...state, value, of, index, labels, label: labels[index]! }
      if (indexAt) b.point = point => indexAt({ ...s, ...point })
      return render(s)
    }
    case "input": {
      const value = String(p["value"]), chars = [...value], caret = state.focused ? Math.min(how.held.caret ?? chars.length, chars.length) : chars.length
      return render({ ...state, value, caret, before: chars.slice(0, caret).join(""), after: chars.slice(caret).join(""), hint: String(p["hint"] ?? ""), most: Number(p["most"] ?? MOST) })
    }
    case "control": return render(state)
    case "button": return render(p["tab"] ? { ...state, ...p["tab"] as object } : state)
    case "slot": return render({ ...state, id: String(p["id"]), filled: listed(p.children).length > 0 })
    case "switch": return render({ ...state, on: p["on"] === true })
    case "bar": return render({ ...state, value: b.value })
    default: return standard()
  }
}

function parts_of(tag: Tag, p: Props, look: Look, has_focus: boolean, caret: number | null): JSX.Child {
  const { color } = look
  switch (tag) {
    case "slider": {
      const c = control_of(tag, p) as Control & { is: "slider" }, share = c.to === c.from ? 0 : (c.value - c.from) / (c.to - c.from), at = `${share * 100}%` as const
      return box({ position: "relative", height: 20 },
        box({ position: "absolute", left: 0, right: 0, top: 8, height: 4, borderRadius: 2, backgroundColor: color, opacity: 0.3 }),
        box({ position: "absolute", left: 0, width: at, top: 8, height: 4, borderRadius: 2, backgroundColor: color }),
        box({ position: "absolute", left: at, top: 0, width: 20, height: 20, margin: [0, 0, 0, -10], borderRadius: 10, backgroundColor: color }))
    }
    case "switch": {
      const on = p["on"] === true
      return box({ width: 18, height: 18, borderRadius: 9, position: "relative", left: on ? 26 : 0, backgroundColor: on ? DARK : color, transition: 0.12 })
    }
    case "choice": {
      const of = p["of"] as readonly unknown[], at = of.indexOf(p["value"]), arrow = (text: string, ends: boolean): JSX.Element => jsx("text", { style: { width: 12, flexShrink: 0, textAlign: "center", opacity: 0.7 }, children: ends ? "\u00a0" : text })
      const dots = of.length > 1 && of.length <= MOST_DOTS && box({ flexDirection: "row", gap: 6 }, ...of.map((_, i) => box({ width: 6, height: 6, borderRadius: 3, backgroundColor: color, opacity: i === at ? 1 : 0.3 })))
      return [arrow("\u2039", at === 0), box({ alignItems: "center", gap: 4 }, jsx("text", { children: said(p, p["value"]) }), dots), arrow("\u203a", at === of.length - 1)]
    }
    case "input": {
      const text = [...p["value"] as string], at = Math.min(caret ?? text.length, text.length), whole = (t: string[]): string => t.join("").replace(/ /g, "\u00a0")
      const line = has_focus ? box({ width: 2, height: look.size * 1.2, margin: [0, -1], backgroundColor: color }) : null
      if (!text.length) return [line, p["hint"] ? jsx("text", { style: { opacity: 0.6 }, children: String(p["hint"]) }) : jsx("text", { children: "\u00a0" })]
      return [at > 0 && jsx("text", { style: { flexShrink: 0 }, children: whole(text.slice(0, at)) }), line, at < text.length && jsx("text", { style: { flexShrink: 0 }, children: whole(text.slice(at)) })]
    }
    default: return p.children
  }
}

/** Whether these views show the same, so that nothing has to be laid out and painted again. */
export function same(a: readonly View[], b: readonly View[]): boolean {
  return a.length === b.length && a.every((v, i) => v.name === b[i]!.name && v.layer === b[i]!.layer && equal(v.root, b[i]!.root))
}
function equal(a: unknown, b: unknown): boolean {
  if (a === b || typeof a === "function" && typeof b === "function") return true
  if (typeof a !== "object" || typeof b !== "object" || !a || !b) return false
  if (Array.isArray(a) && Array.isArray(b)) {
    if (a.length !== b.length) return false
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i] && !equal(a[i], b[i])) return false
    return true
  }
  const names = Object.keys(a)
  if (names.length !== Object.keys(b).length) return false
  // Renderers can close over different state even when the control's value stays the same.
  for (const n of names) { const x = (a as Props)[n], y = (b as Props)[n]; if (x !== y && (LIVE_PROPS.has(n) || !equal(x, y))) return false }
  return true
}

// ---------------------------------------------------------------------------------------------------------------------
// Boxes

/** The style of letters, which boxes take over from the one around them. */
type Color = `#${string}`
interface Look { readonly color: Color; readonly size: number; readonly weight: Weight; readonly family: string; readonly spacing: number; readonly line: number | null; readonly align: "left" | "center" | "right" }
const LOOK: Look = { color: "#ffffff", size: 20, weight: "normal", family: "sans", spacing: 0, line: null, align: "left" }

type Four = readonly [top: number, right: number, bottom: number, left: number]

export interface Box {
  readonly tag: Tag
  /** The name of the screen and the place in it, such as "menu/0/2". A `key` stands in the place of a number. */
  readonly path: string
  readonly name: string | null
  readonly style: JSX.Style
  readonly look: Look
  readonly parent: Box | null
  readonly children: Box[]
  /** From its edge to its content, border included, and from its edge to the others. */
  readonly pad: Four
  readonly margin: Four
  readonly control: Control | null
  /** Optional pointer mapping for a slider or choice. */
  point?: (at: ControlPoint) => number | null
  readonly skinned: boolean
  readonly decoration: boolean
  readonly passThrough: boolean
  readonly hitTest: JSX.Control["hitTest"]
  readonly scrollbar: Theme["scrollbar"]
  /** Whether it shows by its own style that it has the focus. */
  readonly tells: boolean
  /** Whether the keys begin at it. */
  readonly first: boolean
  readonly responds: boolean
  /** A line that shows while the mouse or the focus is on it. */
  readonly tip: string | null
  /** Whether it is gone already and only fades. */
  readonly dead: boolean
  readonly value: number
  /** The part of its picture that shows, and the color that it is multiplied with. */
  readonly cut: Four | null
  /** The size of all of its picture. */
  readonly whole: { readonly width: number; readonly height: number }
  readonly tint: string | null
  /** Which one of the pictures, and its size. */
  matrix?: number[]
  readonly mask: number
  readonly picture: number
  readonly natural: readonly [width: number, height: number]
  readonly letters: Letters | null
  /** What it follows, when it is a mark. The places of all that is in it are beside the point that it stands on. */
  readonly mark: Mark | null
  x: number
  y: number
  width: number
  height: number
  /** Whether a share of its height means something. */
  sure: boolean
  lines: readonly Line[]
  /** How high all that is in a list is, and how much of it is above the top. */
  long: number
  scrolled: number
  /** The width without line breaks inside of words, and without any. */
  range: readonly [least: number, most: number] | null
  /** The height for each width that it was asked for. */
  readonly tall: Map<number, number>
}

interface Mark { readonly over: string | Point; readonly target: Target; readonly up: number; readonly edge: boolean; readonly walls: boolean }

/** Where a mark is in the picture. `x` and `y` are how far its box moves, and `turn` is where its arrows point, clockwise from up. */
export interface Sight { readonly seen: "shows" | "at the edge" | "behind a wall" | "out of view" | "gone"; readonly x: number; readonly y: number; readonly turn: number }

export interface Laid {
  /** The size of the picture, and how many of its pixels make up one of the boxes'. */
  readonly width: number
  readonly height: number
  readonly scale: number
  /** The screens from back to front, each a box as large as the picture. */
  readonly screens: readonly Box[]
  readonly held: Held
  readonly preview?: Box | false | undefined
}

const four = (v: JSX.Sides | undefined): Four => v === undefined ? [0, 0, 0, 0] : typeof v === "number" ? [v, v, v, v] : v.length === 2 ? [v[0], v[1], v[0], v[1]] : v
const NOTHING: readonly [number, number] = [0, 0]
/** The size of a bar and of an arrow without one. */
const BAR: readonly [number, number] = [160, 8]
const ARROW: readonly [number, number] = [24, 24]

function look_of(s: JSX.Style, l: Look): Look {
  if (s.color === undefined && s.fontSize === undefined && s.fontWeight === undefined && s.fontFamily === undefined && s.letterSpacing === undefined && s.lineHeight === undefined && s.textAlign === undefined) return l
  return { color: s.color ?? l.color, size: s.fontSize ?? l.size, weight: s.fontWeight ?? l.weight, family: s.fontFamily ?? l.family, spacing: s.letterSpacing ?? l.spacing, line: s.lineHeight ?? l.line, align: s.textAlign ?? l.align }
}

function new_box(tag: Tag, path: string, parent: Box | null, props: Props, look: Look, means: Now, letters: Letters | null, given: JSX.Style = props.style ?? {}): Box {
  const skinned = !!props["skin"]
  const style: JSX.Style = !skinned && tag in USUAL ? { ...USUAL[tag], ...(tag === "switch" && props["on"] === true ? { backgroundColor: given.color ?? look.color } : {}), ...given } : given
  const ring = props["focusRing"] ?? means.theme?.focusRing
  const p = four(style.padding), b = style.borderWidth ?? 0
  const mask = style.maskImage ? means.pictures.findIndex(x => x.name === style.maskImage) : -1
  if (style.maskImage && mask < 0) throw unknown("maskImage", style.maskImage, means.pictures.map(x => x.name))
  let picture = -1
  if (tag === "image") {
    const src = String(props["src"])
    picture = means.pictures.findIndex(x => x.name === src)
    const cut = props["cut"]
    if (cut !== undefined && !(Array.isArray(cut) && cut.length === 4 && cut.every(finite) && cut[2]! > 0 && cut[3]! > 0)) throw new Refusal(`cut of <image> is ${JSON.stringify(cut)}, and has to be the pixels [left, top, width, height] of the part that shows`, { example: `<image src="icons.png" cut={[64, 0, 32, 32]} />` })
    const tint = props["tint"]
    if (tint !== undefined && wrong("color", tint)) throw new Refusal(`tint of <image> is ${JSON.stringify(tint)}, and has to be ${wrong("color", tint)}`)
    if (picture < 0) throw unknown("picture", src, means.pictures.map(x => x.name), { example: EXAMPLES.image })
  }
  return {
    tag, path, name: props.name ?? (tag === "slot" ? String(props["id"]) : null), style, look: look_of(style, look), parent, children: [], pad: [p[0] + b, p[1] + b, p[2] + b, p[3] + b], margin: four(style.margin),
    responds: !means.dead && (props["whileHover"] !== undefined || skinned || !!means.theme?.style && isControl(tag)),
    skinned, decoration: !!means.decoration, scrollbar: tag === "list" ? (props["scrollbar"] as Theme["scrollbar"]) ?? means.theme?.scrollbar : undefined,
    passThrough: !!parent?.passThrough || props["pointerEvents"] === "none",
    hitTest: props["hitTest"] as JSX.Control["hitTest"],
    control: means.dead || means.decoration || props["disabled"] ? null : control_of(tag, props),
    tells: ring !== undefined ? !ring : skinned || props["focused"] !== undefined || props["whileFocus"] !== undefined,
    first: props["first"] === true, tip: means.dead ? null : (props["tip"] as string | undefined) ?? null, dead: means.dead === true,
    value: tag === "bar" ? Math.max(0, Math.min(1, Number(props["value"] ?? 0))) : 0, cut: (props["cut"] as Four | undefined) ?? null, whole: picture >= 0 ? means.pictures[picture]! : { width: 0, height: 0 }, tint: (props["tint"] as string | undefined) ?? null,
    picture, mask, natural: picture >= 0 ? props["cut"] ? [(props["cut"] as Four)[2], (props["cut"] as Four)[3]] : [means.pictures[picture]!.width, means.pictures[picture]!.height] : tag === "bar" ? BAR : tag === "arrow" ? ARROW : NOTHING,
    letters, mark: tag === "mark" ? mark_of(props, means, path) : null, x: 0, y: 0, width: 0, height: 0, sure: false, lines: [], long: 0, scrolled: 0, range: null, tall: new Map(),
  }
}

function mark_of(p: Props, means: Means, path: string): Mark {
  const over = p["over"] as string | Point
  let target: Target = [0, 0, 0, 0]
  try { if (means.find) target = means.find(over) } catch (e) { throw e instanceof Refusal ? new Refusal(e.why, { ...e.more, at: `ui/${path.split("/")[0]}.tsx` }) : e }
  return { over, target, up: Number(p["up"] ?? 0.1), edge: p["out_of_view"] === "edge", walls: p["behind_walls"] === "hide" }
}

/** Marks go anywhere in the picture, so they can't be part of a list or a button, and nobody can press what moves with the world. */
function check_place(tag: Tag, parent: Box): void {
  const around = (...tags: Tag[]): Box | null => { for (let b: Box | null = parent; b; b = b.parent) if (tags.includes(b.tag)) return b; return null }
  if (tag === "arrow" && !around("mark")) throw new Refusal("an <arrow> points to what the <mark> around it is over, so it has to be in one", { example: EXAMPLES.arrow })
  if (tag === "mark") { const b = around("list", "mark", "button", "slot"); if (b) throw new Refusal(`a <mark> can't be inside of a <${b.tag}>`, { example: EXAMPLES.mark }) }
  if ((tag === "list" || isControl(tag)) && around("mark")) throw new Refusal(`a <${tag}> can't be inside of a <mark>`, { valid: ["box", "text", "image", "bar", "arrow"], example: EXAMPLES.mark })
}

/** Text of one look, inside of a text or beside boxes. */
interface Run { readonly text: string; readonly look: Look }

const is_words = (c: JSX.Child): c is string | number => typeof c === "string" || typeof c === "number"

function runs_of(c: JSX.Child, look: Look, into: Run[]): Run[] {
  if (is_words(c)) into.push({ text: String(c), look })
  else if (Array.isArray(c)) for (const x of c as readonly JSX.Child[]) runs_of(x, look, into)
  else if (c && typeof c === "object") {
    const made = c as Made
    if (made.tag !== "text" && made.tag !== "fragment") throw new Refusal(`a <${made.tag}> can't be inside of a <text>`, { valid: ["text"], example: `<text>Press <text style={{ fontWeight: "bold" }}>E</text> to open</text>` })
    runs_of(made.props.children, look_of(made.props.style ?? {}, look), into)
  }
  return into
}

/** Makes boxes of children. Words beside each other become one text. */
function fill(parent: Box, children: JSX.Child, means: Now): void {
  const taken = new Set<string>()
  let count = 0
  const total = Array.isArray(children) && means.moves ? listed(children).length : 1
  let words: Run[] = [], words_at = ""
  const end_words = (): void => {
    if (words.some(r => r.text.trim() !== "")) parent.children.push(new_box("text", words_at, parent, {}, parent.look, means, letters_of(words, parent.look, means.fonts)))
    words = []
  }
  const add = function add(c: JSX.Child, at: string): void {
    if (is_words(c)) {
      if (!words.length) words_at = `${parent.path}/${at || "0"}`
      words.push({ text: String(c), look: parent.look })
    } else if (Array.isArray(c)) (c as readonly JSX.Child[]).forEach((x, i) => add(x, at === "" ? String(i) : `${at}.${i}`))
    else if (c && typeof c === "object") {
      const { tag, key, props } = c as Made
      const place = key ?? (at === "" ? "0" : at)
      if (tag === "fragment") return add(props.children, place)
      end_words()
      if (props.style?.display === "none") return
      if (isControl(tag)) for (let b: Box | null = parent; b; b = b.parent) if (isControl(b.tag)) throw new Refusal(`a <${tag}> can't be inside of a <${b.tag}>`, { example: EXAMPLES[tag] })
      check_place(tag, parent)
      let path = `${parent.path}/${place}`
      while (taken.has(path)) path += "'"
      taken.add(path)
      const child = themed(c as Made, path, means)
      if (child.props.style?.display !== "none") grow(path, child, style_now(path, child))
    }
  }
  const style_now = (path: string, c: Made): JSX.Style => {
    const s = c.tag === "bar" && (c.props.style?.transition !== undefined || c.props["transition"] !== undefined) ? { ...c.props.style, $value: c.props["value"] } as JSX.Style : c.props.style ?? {}
    const focus = means.held.focus === path && !means.dead && !c.props["disabled"]
    if (means.dead) return means.moves?.freeze(path) ?? s
    if (means.moves) return means.moves.style(path, parent.path, count++, total, c, s, c.props as JSX.MotionProps, focus, means.held.hover === path)
    return focus && c.props["focused"] ? { ...s, ...c.props["focused"] as JSX.Style } : s
  }
  const grow = (path: string, { tag: of_what, props }: Made, style: JSX.Style, how = means, at = parent.children.length): void => {
    const tag = of_what as Tag, value = (style as Props)["$value"], given = value === undefined ? props : { ...props, value }
    let look = look_of(style, parent.look)
    if (tag === "text" && props["subtitles"] === true) look = { ...look, size: look.size * (means.subtitles ?? 1) }
    const made = new_box(tag, path, parent, given, parent.look, how, tag === "text" ? letters_of(runs_of(props.children, look, []), look, means.fonts) : null, style)
    parent.children.splice(at, 0, made)
    if (tag !== "text") fill(made, contents(made, given, how), how)
  }
  add(children, "")
  end_words()
  if (means.moves && !means.dead) for (const g of means.moves.gone(parent.path)) grow(g.path, g.made as Made, g.style, { ...means, dead: true }, Math.min(g.index, parent.children.length))
}

// ---------------------------------------------------------------------------------------------------------------------
// Text

/** A text as its characters, without the spaces that nobody sees. */
interface Letters {
  readonly codes: readonly number[]
  /** How far each one moves the next. */
  readonly steps: readonly number[]
  readonly fonts: readonly Font[]
  readonly looks: readonly Look[]
  /** Whether a line may end after it. */
  readonly ends: readonly boolean[]
  readonly look: Look
  readonly least: number
  readonly most: number
}

/** A line of a text: its characters, and where it is in the content of its box. */
interface Line { readonly from: number; readonly to: number; readonly width: number; readonly x: number; readonly y: number; readonly height: number; readonly base: number }

const SPACE = 32, BREAK = 10, HYPHEN = 45, EN_DASH = 0x2013, EM_DASH = 0x2014
/** Whether a character is one of Japanese or Chinese, between any two of which a line can end, but for the marks that stay at a word. */
const is_large = (c: number): boolean => c >= 0x2e80 && c <= 0x9fff || c >= 0xf900 && c <= 0xfaff || c >= 0xff00 && c <= 0xffef || c >= 0x20000 && c <= 0x3ffff
const is_foreign = (c: number): boolean => is_large(c) || c >= 0x1100 && c <= 0x11ff || c >= 0x3130 && c <= 0x318f || c >= 0xac00 && c <= 0xd7af
const STAYS_BEHIND = new Set([...",.!?)]}:;\u2026\u3001\u3002\u300d\u300f\u3011\u3009\u300b\uff09\uff0c\uff0e\uff1a\uff1b\uff01\uff1f\u30fc\u3041\u3043\u3045\u3047\u3049\u3063\u3083\u3085\u3087\u308e\u30a1\u30a3\u30a5\u30a7\u30a9\u30c3\u30e3\u30e5\u30e7\u30ee"].map(x => x.codePointAt(0)!))
const STAYS_BEFORE = new Set([..."([{\u300c\u300e\u3010\u3008\u300a\uff08"].map(x => x.codePointAt(0)!))
const is_letter = (c: number): boolean => c >= 65 && c <= 90 || c >= 97 && c <= 122 || c >= 0xc0

/** The font that has a character: that of the look, or another one that does. */
function font_for(c: number, l: Look, fonts: Fonts): Font {
  const own = font_of(l, fonts)
  if (own.widths[c] !== undefined) return own
  for (const f of ["sans", "mono", "serif"] as const) if (fonts[f][l.weight].widths[c] !== undefined) return fonts[f][l.weight]
  if (fonts.large?.[l.weight].widths[c] !== undefined) return fonts.large[l.weight]
  return own
}

function letters_of(runs: readonly Run[], look: Look, all: Fonts): Letters {
  const codes: number[] = [], steps: number[] = [], fonts: Font[] = [], looks: Look[] = [], ends: boolean[] = []
  const drop = (): void => { codes.pop(); steps.pop(); fonts.pop(); looks.pop() }
  for (const { text, look: l } of runs) {
    const own = font_of(l, all)
    for (const letter of text) {
      let c = letter.codePointAt(0)!
      if (c === 9 || c === 13) c = SPACE
      const before = codes[codes.length - 1]
      if ((c === SPACE || c === BREAK) && before === SPACE) {
        if (c === SPACE) continue
        drop()
      }
      if (c === SPACE && (before === undefined || before === BREAK)) continue
      const font = own.widths[c] !== undefined ? own : font_for(c, l, all), k = codes.length - 1
      let closer = 0
      if (k >= 0 && fonts[k] === font && looks[k] === l) {
        const row = font.first[before!], column = font.second[c]
        if (row !== undefined && column !== undefined) closer = (font.between[row]![column] ?? 0) / font.em * l.size
      }
      // A space keeps what moves it, since it goes when the line ends before it.
      if (closer && c !== SPACE) { steps[k]! += closer; closer = 0 }
      codes.push(c)
      steps.push(c === BREAK ? 0 : (font.widths[c] ?? font.em * 0.6) / font.em * l.size + l.spacing + closer)
      fonts.push(font)
      looks.push(l)
    }
  }
  while (codes[codes.length - 1] === SPACE) drop()
  let word = 0, line = 0, least = 0, most = 0
  for (let i = 0; i < codes.length; i++) {
    const c = codes[i]!, next = codes[i + 1] ?? 0
    const end = c === SPACE || c === BREAK || c === EN_DASH && next !== SPACE || c === EM_DASH && next !== SPACE || next === EM_DASH && c !== SPACE || c === HYPHEN && is_letter(next) && is_letter(codes[i - 1] ?? 0)
      || (is_large(c) || is_large(next)) && next !== 0 && !STAYS_BEHIND.has(next) && !STAYS_BEFORE.has(c)
    ends.push(end)
    line += steps[i]!
    if (c !== SPACE) word += steps[i]!
    if (word > least) least = word
    if (c !== SPACE && line > most) most = line
    if (end) word = 0
    if (c === BREAK) line = 0
  }
  return { codes, steps, fonts, looks, ends, look, least, most }
}

/** How far a line reaches above and below what its letters stand on. */
function reach(l: Look, fonts: Fonts): readonly [up: number, down: number] {
  const f = font_of(l, fonts), up = Math.round(f.up / f.em * l.size), down = Math.round(f.down / f.em * l.size)
  const height = l.line === null ? up + down + Math.round(f.gap / f.em * l.size) : l.line * l.size
  const above = up + Math.floor((height - up - down) / 2)
  return [above, height - above]
}

/** Breaks a text into lines that are no wider than `width`, where that can be. */
function lines_of(t: Letters, width: number, fonts: Fonts): Line[] {
  const out: Line[] = [], plain = reach(t.look, fonts), n = t.codes.length
  let from = 0, y = 0
  const add = (to: number, next: number): void => {
    while (to > from && t.codes[to - 1] === SPACE) to--
    let [up, down] = plain, wide = 0, last = t.look
    for (let i = from; i < to; i++) {
      wide += t.steps[i]!
      if (t.looks[i] === last) continue
      last = t.looks[i]!
      const r = reach(last, fonts)
      up = Math.max(up, r[0])
      down = Math.max(down, r[1])
    }
    const spare = width - wide
    out.push({ from, to, width: wide, x: t.look.align === "center" ? spare / 2 : t.look.align === "right" ? spare : 0, y, height: up + down, base: y + up })
    from = next
    y += up + down
  }
  let wide = 0, can = -1, wide_there = 0
  for (let i = 0; i < n; i++) {
    const c = t.codes[i]!
    if (c === BREAK) { add(i, i + 1); wide = 0; can = -1; continue }
    wide += t.steps[i]!
    // The breaks inside of a word that is too long are not there, so this is about whole words.
    if (c !== SPACE && wide > width + 0.01 && can >= from) {
      add(can + 1, can + 1)
      wide -= wide_there
      can = -1
    }
    if (t.ends[i]) { can = i; wide_there = wide }
  }
  if (from < n) add(n, n)
  return out
}

// ---------------------------------------------------------------------------------------------------------------------
// Layout, after https://www.w3.org/TR/css-flexbox-1/#layout-algorithm. A width comes from outside, a height from inside.

const of = (size: JSX.Size | undefined, whole: number | null): number | null =>
  size === undefined ? null : typeof size === "number" ? size : whole === null ? null : parseFloat(size) / 100 * whole
const pixels = (size: JSX.Size | undefined): number | undefined => typeof size === "number" ? size : undefined
const between = (v: number, least: number, most: number): number => Math.max(Math.min(v, most), least)

const fit_width = (b: Box, v: number, whole: number | null): number => between(v, Math.max(of(b.style.minWidth, whole) ?? 0, b.pad[1] + b.pad[3]), of(b.style.maxWidth, whole) ?? Infinity)
const fit_height = (b: Box, v: number, whole: number | null): number => between(v, Math.max(of(b.style.minHeight, whole) ?? 0, b.pad[0] + b.pad[2]), of(b.style.maxHeight, whole) ?? Infinity)

const is_row = (b: Box): boolean => b.style.flexDirection === "row"
const is_loose = (b: Box): boolean => b.style.position === "absolute" || b.tag === "mark"
const align_of = (b: Box, c: Box): "stretch" | "flex-start" | "center" | "flex-end" => c.style.alignSelf ?? b.style.alignItems ?? "stretch"

/** The least and the greatest width that the content asks for, with padding and border. */
function range_of(b: Box): readonly [least: number, most: number] {
  if (b.range) return b.range
  const pad = b.pad[1] + b.pad[3]
  let least = 0, most = 0
  if (b.letters) { least = b.letters.least; most = b.letters.most }
  else if (b.tag === "bar" && !b.skinned || b.tag === "arrow") least = most = b.natural[0]
  else if (b.tag === "image") least = most = wide_for(b, fit_height(b, pixels(b.style.height) ?? b.natural[1] + b.pad[0] + b.pad[2], null)) - pad
  else {
    const row = is_row(b), wraps = b.style.flexWrap === "wrap", high = pixels(b.style.height), high_in = high === undefined || wraps ? null : high - b.pad[0] - b.pad[2]
    let count = 0
    for (const c of b.children) {
      if (is_loose(c)) continue
      const own = pixels(c.style.width) ?? (row && c.tag === "image" && c.style.height === undefined && high_in !== null && align_of(b, c) === "stretch" ? wide_for(c, fit_height(c, high_in - c.margin[0] - c.margin[2], null)) : undefined), r = own !== undefined ? [own, own] as const : c.tag === "image" && c.style.width !== undefined ? [0, range_of(c)[1]] as const : range_of(c), around = c.margin[1] + c.margin[3]
      const low = Math.max(pixels(c.style.minWidth) ?? 0, c.pad[1] + c.pad[3]), top = pixels(c.style.maxWidth) ?? Infinity
      const l = between(r[0], low, top) + around, m = between(r[1], low, top) + around
      least = row && !wraps ? least + l : Math.max(least, l)
      most = row ? most + m : Math.max(most, m)
      count++
    }
    const gaps = row && count > 1 ? (count - 1) * (b.style.gap ?? 0) : 0
    if (!wraps) least += gaps
    most += gaps
  }
  return b.range = [least + pad, most + pad]
}

/** The width that a picture of this height keeps its shape with. */
const wide_for = (b: Box, height: number): number => Math.max(0, height - b.pad[0] - b.pad[2]) * b.natural[0] / b.natural[1] + b.pad[1] + b.pad[3]

const shrunk = (b: Box, room: number): number => { const [least, most] = range_of(b); return Math.min(most, Math.max(least, room)) }

/** The height of a box of this width that its content asks for. */
function height_of(b: Box, width: number, means: Means): number {
  const known = b.tall.get(width)
  if (known !== undefined) return known
  const inner = Math.max(0, width - b.pad[1] - b.pad[3])
  let h = 0
  if (b.letters) for (const l of lines_of(b.letters, inner, means.fonts)) h += l.height
  else if (b.tag === "image") h = inner * b.natural[1] / b.natural[0]
  else if (b.tag === "bar" && !b.skinned || b.tag === "arrow") h = b.natural[1]
  else h = flow(b, inner, null, false, false, means)
  h += b.pad[0] + b.pad[2]
  b.tall.set(width, h)
  return h
}

/** A child on its line. `size` is along the line and `across` is the other one, which follows from it where a picture is `shaped`. */
interface Item { readonly box: Box; readonly base: number; readonly least: number; readonly most: number; readonly around: number; readonly grow: number; readonly shrink: number; readonly inside: number; size: number; across: number; held: boolean; sure: boolean; readonly shaped: boolean }

function item_in_row(b: Box, c: Box, width: number, height: number | null, sure: boolean): Item {
  const s = c.style, own = of(s.width, width), pad = c.pad[1] + c.pad[3], most = of(s.maxWidth, width) ?? Infinity
  const content = range_of(c)
  let natural = content[1], least = content[0]
  if (c.tag === "image") {
    const tall = of(s.height, sure ? height : null) ?? (s.height === undefined && sure && height !== null && align_of(b, c) === "stretch" && b.style.flexWrap !== "wrap" ? height - c.margin[0] - c.margin[2] : null)
    if (tall !== null) natural = least = wide_for(c, fit_height(c, tall, height))
  }
  const low = Math.max(of(s.minWidth, width) ?? (c.tag === "list" ? 0 : Math.min(own ?? Infinity, least, most)), pad)
  const base = Math.max(s.flex !== undefined ? 0 : own ?? natural, pad)
  return { box: c, base, least: low, most: Math.max(most, low), around: c.margin[1] + c.margin[3], grow: s.flexGrow ?? s.flex ?? 0, shrink: s.flexShrink ?? 1, inside: base - pad, size: between(base, low, most), across: 0, held: false, sure: false, shaped: false }
}

function item_in_column(b: Box, c: Box, width: number, height: number | null, sure: boolean, means: Means): Item {
  const s = c.style, pad = c.pad[0] + c.pad[2], room = width - c.margin[1] - c.margin[3]
  const own = of(s.height, sure ? height : null), most = of(s.maxHeight, sure ? height : null) ?? Infinity
  let wide = of(s.width, width) ?? (align_of(b, c) === "stretch" && b.style.flexWrap !== "wrap" ? room : null)
  const shaped = c.tag === "image" && wide === null
  if (wide === null) wide = shaped && own !== null ? wide_for(c, fit_height(c, own, height)) : shrunk(c, room)
  const across = fit_width(c, wide, width), content = shaped && own !== null ? c.natural[1] + pad : height_of(c, across, means)
  const low = Math.max(of(s.minHeight, sure ? height : null) ?? (c.tag === "list" ? 0 : Math.min(own ?? Infinity, content, most)), pad)
  const base = Math.max(s.flex !== undefined ? sure ? 0 : content : own ?? content, pad)
  return { box: c, base, least: low, most: Math.max(most, low), around: c.margin[0] + c.margin[2], grow: s.flexGrow ?? s.flex ?? 0, shrink: s.flexShrink ?? (b.tag === "list" ? 0 : 1), inside: base - pad, size: between(base, low, most), across, held: false, sure: own !== null || sure, shaped }
}

/** Shares the room of a line out, as in 9.7 of the specification. */
function share_out(line: readonly Item[], room: number): void {
  let used = 0
  for (const i of line) used += i.size + i.around
  const grows = used < room
  let left = room
  for (const i of line) {
    i.held = (grows ? i.grow : i.shrink) === 0 || (grows ? i.base > i.size : i.base < i.size)
    left -= (i.held ? i.size : i.base) + i.around
  }
  const first = left
  while (line.some(i => !i.held)) {
    let factors = 0, weights = 0, free = room
    for (const i of line) {
      free -= (i.held ? i.size : i.base) + i.around
      if (!i.held) { factors += grows ? i.grow : i.shrink; weights += i.shrink * i.inside }
    }
    if (factors < 1 && Math.abs(first * factors) < Math.abs(free)) free = first * factors
    let off = 0
    const wants = line.map(i => {
      if (i.held) return 0
      const want = grows ? i.base + free * i.grow / factors : weights > 0 ? i.base + free * i.shrink * i.inside / weights : i.base
      off += between(want, i.least, i.most) - want
      return want
    })
    line.forEach((i, k) => {
      if (i.held) return
      const want = wants[k]!, now = between(want, i.least, i.most)
      i.size = now
      if (Math.abs(off) < 1e-6 || (off > 0 ? now > want : now < want)) i.held = true
    })
  }
}

/** Where things begin along a line with `free` left over, and what is between them beside the gap. */
function spread(how: JSX.Style["justifyContent"], free: number, count: number): readonly [start: number, step: number] {
  switch (how) {
    case "center": return [free / 2, 0]
    case "flex-end": return [free, 0]
    case "space-between": return [0, free > 0 && count > 1 ? free / (count - 1) : 0]
    case "space-around": return free > 0 ? [free / count / 2, free / count] : [0, 0]
    case "space-evenly": return free > 0 ? [free / (count + 1), free / (count + 1)] : [0, 0]
    default: return [0, 0]
  }
}

/**
 * Lays out the children of a box whose content is `width` wide, and `height` high where that is known. `sure` is whether shares
 * of that height mean something. Returns the height of the content, and only moves the children when it is `last`.
 */
function flow(b: Box, width: number, height: number | null, sure: boolean, last: boolean, means: Means): number {
  const row = is_row(b), wraps = b.style.flexWrap === "wrap", gap = b.style.gap ?? 0, room = row ? width : height
  const limit = room ?? (pixels(b.style.maxHeight) ?? Infinity) - b.pad[0] - b.pad[2]
  const lines: Item[][] = []
  let line: Item[] = [], used = 0
  for (const c of b.children) {
    if (is_loose(c)) continue
    const i = row ? item_in_row(b, c, width, height, sure) : item_in_column(b, c, width, height, sure, means), size = i.size + i.around
    if (wraps && line.length && used + gap + size > limit + 0.01) { lines.push(line); line = []; used = 0 }
    used += size + (line.length ? gap : 0)
    line.push(i)
  }
  if (line.length) lines.push(line)

  const other = row ? height : width
  const wide: number[] = []
  let long = 0
  for (const l of lines) {
    const gaps = (l.length - 1) * gap
    if (room !== null) share_out(l, room - gaps)
    let across = 0, sum = gaps
    for (const i of l) {
      const c = i.box, whole = sure ? height : null
      if (row) {
        const own = of(c.style.height, whole)
        i.across = fit_height(c, own ?? height_of(c, i.size, means), whole)
        i.sure = own !== null
      } else if (i.shaped) i.across = fit_width(c, wide_for(c, i.size), width)
      across = Math.max(across, i.across + (row ? c.margin[0] + c.margin[2] : c.margin[1] + c.margin[3]))
      sum += i.size + i.around
    }
    wide.push(!wraps && other !== null ? other : across)
    long = Math.max(long, sum)
  }
  let all = (lines.length - 1) * gap
  for (const w of wide) all += w
  if (wraps && other !== null && all < other) {
    const more = (other - all) / wide.length
    wide.forEach((_, k) => { wide[k]! += more })
  }
  const content = Math.max(0, row ? all : long)
  if (!last || room === null) return content

  let at = row ? b.pad[0] : b.pad[3]
  lines.forEach((l, k) => {
    let sum = (l.length - 1) * gap
    for (const i of l) sum += i.size + i.around
    const [start, step] = spread(b.style.justifyContent, room - sum, l.length)
    let along = (row ? b.pad[3] : b.pad[0]) + start
    for (const i of l) {
      const c = i.box, m = c.margin, align = align_of(b, c), before = row ? m[0] : m[3], around = row ? m[0] + m[2] : m[1] + m[3]
      if (align === "stretch" && (row ? c.style.height : c.style.width) === undefined) {
        i.across = row ? fit_height(c, wide[k]! - around, sure ? height : null) : fit_width(c, wide[k]! - around, width)
        if (row) i.sure = true
      }
      const free = wide[k]! - i.across - around, down = at + before + (align === "center" ? free / 2 : align === "flex-end" ? free : 0)
      c.x = row ? along + m[3] : down
      c.y = row ? down : along + m[0]
      arrange(c, row ? i.size : i.across, row ? i.across : i.size, i.sure, means)
      along += i.size + i.around + gap + step
    }
    at += wide[k]! + gap
  })
  return content
}

/** Gives a box its size and lays out what is in it. */
function arrange(b: Box, width: number, height: number, sure: boolean, means: Means): void {
  b.width = width
  b.height = height
  b.sure = sure
  const inner = Math.max(0, width - b.pad[1] - b.pad[3])
  if (b.letters) b.lines = lines_of(b.letters, inner, means.fonts)
  else if (b.children.length) b.long = flow(b, inner, Math.max(0, height - b.pad[0] - b.pad[2]), sure, true, means) + b.pad[0] + b.pad[2]
}

/** Turns places in the parent into places on the screen, and lays out what is taken out of the flow. */
function settle(b: Box, x: number, y: number, held: Held, means: Means): void {
  b.x = x
  b.y = y
  if (b.tag === "list") b.scrolled = between(held.scroll[b.path] ?? 0, 0, Math.max(0, b.long - b.height))
  // A text that is longer than its input shows where the letters go in, or its beginning.
  const line = b.control?.is === "input" && !b.skinned ? b.children.find(c => c.tag === "box") : undefined
  const slid = line ? Math.max(0, line.x + line.width - (b.width - b.pad[1])) : 0
  const width = b.width - b.pad[1] - b.pad[3], height = b.sure ? b.height - b.pad[0] - b.pad[2] : null
  for (const c of b.children) {
    const s = c.style
    if (is_loose(c)) { lay_loose(c, b, held, means); continue }
    let dx = 0, dy = 0
    if (s.position === "relative") {
      dx = of(s.left, width) ?? -(of(s.right, width) ?? 0)
      dy = of(s.top, height) ?? -(of(s.bottom, height) ?? 0)
    }
    settle(c, x + c.x + dx - slid, y + c.y + dy - b.scrolled, held, means)
  }
  // A scrollbar follows the viewport. It never contributes to the measured content or captures input.
  if (b.scrollbar && scrolls(b) && !b.decoration) {
    const now: Now = { ...means, held, decoration: true, dead: b.dead }
    const track = new_box("box", b.path + "/@scroll", b, { style: { position: "relative" } }, b.look, now, null)
    fill(track, b.scrollbar({ path: b.path, width: b.width, height: b.height, offset: b.scrolled, extent: b.long, fraction: b.scrolled / (b.long - b.height), visible: b.height / b.long }), now)
    arrange(track, b.width, b.height, true, means)
    settle(track, x, y, held, means)
    b.children.push(track)
  }
}

/** Where something begins between two edges when it has none of its own, and the room that it has there. */
function alone(how: "flex-start" | "center" | "flex-end", from: number, to: number, least: number, most: number): readonly [room: number, begin: (size: number) => number] {
  if (how === "center") return [2 * Math.min((from + to) / 2 - least, most - (from + to) / 2), size => (from + to - size) / 2]
  return how === "flex-end" ? [to - least, size => to - size] : [most - from, () => from]
}

/** Something with `position: "absolute"` goes by the edges of the nearest box around it that has a position, or of the screen. */
function lay_loose(c: Box, parent: Box, held: Held, means: Means): void {
  if (c.mark) { lay_mark(c, held, means); return }
  let around = parent
  while (around.parent && around.style.position === undefined) around = around.parent
  const s = c.style, m = c.margin, p = parent.pad, b = around.style.borderWidth ?? 0, w = around.width - b * 2, h = around.height - b * 2
  const x = around.x + b, y = around.y + b - around.scrolled
  const left = of(s.left, w), right = of(s.right, w), top = of(s.top, h), bottom = of(s.bottom, h)

  // Without edges it is where it would be if it were alone in its parent.
  const align = align_of(parent, c), justify = parent.style.justifyContent ?? "flex-start"
  const across = align === "stretch" ? "flex-start" : align, along = justify === "space-between" ? "flex-start" : justify === "space-around" || justify === "space-evenly" ? "center" : justify
  const [wide, begin_x] = alone(is_row(parent) ? along : across, parent.x + p[3], parent.x + parent.width - p[1], x, x + w)
  const [, begin_y] = alone(is_row(parent) ? across : along, parent.y + p[0] - parent.scrolled, parent.y + parent.height - p[2] - parent.scrolled, y, y + h)

  const room = (left === null && right === null ? wide : w - (left ?? 0) - (right ?? 0)) - m[1] - m[3], tall = h - (top ?? 0) - (bottom ?? 0) - m[0] - m[2]
  const own = of(s.height, h), fills = c.tag !== "image"
  const width = fit_width(c, of(s.width, w) ?? (!fills ? wide_for(c, fit_height(c, own ?? c.natural[1] + c.pad[0] + c.pad[2], h)) : left !== null && right !== null ? room : shrunk(c, room)), w)
  const height = fit_height(c, own ?? (fills && top !== null && bottom !== null ? tall : height_of(c, width, means)), h)
  arrange(c, width, height, own !== null || top !== null && bottom !== null, means)
  settle(c, left !== null ? x + left + m[3] : right !== null ? x + w - right - m[1] - width : begin_x(width + m[1] + m[3]) + m[3],
    top !== null ? y + top + m[0] : bottom !== null ? y + h - bottom - m[2] - height : begin_y(height + m[0] + m[2]) + m[0], held, means)
}

/** A mark stands with the middle of its lower edge on the point 0, 0, and is as large as what is in it. */
function lay_mark(c: Box, held: Held, means: Means): void {
  const { width: w, height: h } = root_of(c), s = c.style, own = of(s.height, h)
  const width = fit_width(c, of(s.width, w) ?? shrunk(c, w), w), height = fit_height(c, own ?? height_of(c, width, means), h)
  arrange(c, width, height, own !== null, means)
  settle(c, -width / 2, -height, held, means)
}

/** One scale for layout, pointers and world.uiSize, including when the window changes shape. */
export function layoutSize(width: number, height: number, size = 1, uiScale?: Means["uiScale"]): { width: number; height: number; scale: number } {
  const scale = (uiScale ? uiScale(width, height) : height / 1080) * size
  if (!finite(scale) || scale <= 0) throw new Refusal("uiScale must return a finite number above zero", { at: "game.ts" })
  return { width: width / scale, height: height / scale, scale }
}

/** Gives all that shows a place on a picture of this size. What is held of things that are gone is gone too. */
export function lay(views: readonly View[], width: number, height: number, means: Means, held: Held = UNTOUCHED): Laid {
  const { scale } = layoutSize(width, height, means.size, means.uiScale), now: Now = { ...means, held }
  means.moves?.begin()
  const lay_root = (name: string, made: JSX.Child, how = now): Box => {
    const root = new_box("box", name, null, { name }, LOOK, how, null)
    fill(root, made, how)
    arrange(root, width / scale, height / scale, true, means)
    settle(root, 0, 0, held, means)
    return root
  }
  const screens = [...views].sort((a, b) => a.layer - b.layer).map(v => lay_root(v.name, v.root))
  const scroll: Record<string, number> = {}, there = new Map<string, Box>()
  for (const root of screens) each(root, b => {
    if (b.scrolled > 0) scroll[b.path] = b.scrolled
    if (b.control || b.tip !== null || b.responds) there.set(b.path, b)
  })
  const kept = (path: string | null | undefined): Box | undefined => typeof path === "string" ? there.get(path) : undefined
  const focus = kept(held.focus), hover = kept(held.hover), about = hover ?? focus
  const tooltip = means.theme?.tooltip
  if (about?.tip && tooltip !== false) {
    const tip = (name: string, child: JSX.Child): Box => lay_root(name, child, { ...now, decoration: true })
    screens.push(tooltip ? tip(TIP, tooltip({
      text: about.tip, path: about.path, x: about.x, y: about.y, width: about.width, height: about.height,
      screenWidth: width / scale, screenHeight: height / scale,
    })) : lay_tip(about, about.tip, tip))
  }
  const lifted = kept(held.lifted), drag = means.theme?.dragPreview
  let preview: Box | false | undefined
  if (lifted?.control?.is === "slot" && drag !== undefined) {
    const { id, children } = lifted.control
    preview = drag && lay_root("@drag", drag({ id, children, width: lifted.width, height: lifted.height }), { ...now, decoration: true })
  }
  means.moves?.end()
  const next: { focus: string | null; scroll: Record<string, number>; hover?: string; grab?: string; lifted?: string; caret?: number } = { focus: focus?.control ? focus.path : null, scroll }
  if (hover) next.hover = hover.path
  if (kept(held.grab)?.control) next.grab = held.grab!
  if (kept(held.lifted)?.control) next.lifted = held.lifted!
  if (focus?.control?.is === "input" && typeof held.caret === "number") next.caret = Math.min(held.caret, [...focus.control.value].length)
  geometry(screens)
  return { width, height, scale, screens, held: next, preview }
}

/** The name of the screen that shows the line for what the mouse or the focus is on. */
export const TIP = "tip"
/** Pixels between that line and what it is about. */
const BESIDE = 10
/** Puts a line above what it is about, or below that where there is no room. */
function lay_tip(b: Box, text: string, lay_root: (name: string, made: JSX.Element) => Box): Box {
  const line = (at: JSX.Style): JSX.Element => box({ position: "absolute", maxWidth: 420, padding: [8, 12], borderRadius: 6, backgroundColor: "#0e1013f2", borderWidth: 1, borderColor: "#ffffff30", ...at }, jsx("text", { style: { fontSize: 18 }, children: text }))
  const whole = root_of(b), measured = lay_root(TIP, line({ left: 0, top: 0 }))
  if (!measured.children.length) return measured
  const { width, height } = measured.children[0]!
  const above = b.y - BESIDE - height
  return lay_root(TIP, line({ left: between(b.x + b.width / 2 - width / 2, BESIDE, Math.max(whole.width - width - BESIDE, BESIDE)), top: above >= BESIDE ? above : b.y + b.height + BESIDE, width: width + 0.5 }))
}

// Children also point back to their parents for layout and hit testing.
// Release the private tree when its screen is replaced so that QuickJS
// can reclaim it immediately instead of waiting for cyclic collection.
function releaseTree(b: Box): void {
  if (!b.children.length) return
  for (const child of b.children) releaseTree(child)
  b.children.length = 0
}
export function releaseLayout(laid: Laid): void {
  for (const screen of laid.screens) releaseTree(screen)
  if (laid.preview) releaseTree(laid.preview)
}

function each(b: Box, what: (b: Box) => void): void {
  what(b)
  for (const c of b.children) each(c, what)
}

// ---------------------------------------------------------------------------------------------------------------------
// Areas

/** Edges: from x and y, up to x and y. */
type Area = readonly [left: number, top: number, right: number, bottom: number]

const area_of = (b: Box): Area => [b.x, b.y, b.x + b.width, b.y + b.height]
const both = (a: Area, b: Area): Area => [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])]
const wide = (a: Area): number => a[2] - a[0]
const high = (a: Area): number => a[3] - a[1]
const is_there = (a: Area): boolean => wide(a) >= 1 && high(a) >= 1
/** The part of a list that shows what is in it. */
const window_of = (b: Box): Area => { const e = b.style.borderWidth ?? 0; return [b.x + e, b.y + e, b.x + b.width - e, b.y + b.height - e] }
const root_of = (b: Box): Box => { while (b.parent) b = b.parent; return b }
const mark_around = (b: Box): Box | null => { for (let p: Box | null = b; p; p = p.parent) if (p.mark) return p; return null }
/** The marks of a screen, with the opacity of the boxes that they are in. */
function marks_in(b: Box, outside = 1, found: [mark: Box, outside: number][] = []): [Box, number][] {
  const opacity = outside * (b.style.opacity ?? 1)
  for (const c of b.children) {
    if (c.mark) found.push([c, opacity])
    else if (c.children.length) marks_in(c, opacity, found)
  }
  return found
}
/** All marks, in the order that `paint` has them in. */
export const marks = (laid: Laid): Box[] => laid.screens.flatMap(root => marks_in(root).map(m => m[0]))
const scrolls = (b: Box): boolean => b.tag === "list" && b.long > b.height + 0.01

/** What shows of an area in a box. With `ever`, how far lists are scrolled does not matter. */
function shown(b: Box, a: Area, ever = false): Area {
  if (mark_around(b)) return a
  for (let p = b.parent; p; p = p.parent) {
    if (p.tag !== "list") continue
    const w = window_of(p)
    a = ever && scrolls(p) ? [Math.max(a[0], w[0]), w[1], Math.min(a[2], w[2]), w[3]] : both(a, w)
  }
  return both(a, area_of(root_of(b)))
}

// ---------------------------------------------------------------------------------------------------------------------
// Painting

/** Layout stays in local coordinates. Blood composes the transformed branches in parent order in one call. */
export function geometry(screens: readonly Box[], moves?: Moves): void {
  const data: number[] = [], boxes: Box[] = []
  // Named recursion here and in paint avoids a closure pointing to itself.
  // That would keep the frame's arrays alive until the next cycle collection.
  const visit = function visit(b: Box, parent: number): void {
    const s = b.style
    // Controls and implicit relative positions can have a copy of the bound style.
    if (moves && (b.tag in USUAL || s.position === "relative")) {
      const current = moves.current(b.path)
      if (current && current !== s) Object.assign(s, current)
    }
    if (b.mark) parent = 0
    if (parent || s.x !== undefined || s.y !== undefined || s.scale !== undefined || s.scaleX !== undefined || s.scaleY !== undefined || s.rotate !== undefined || s.skewX !== undefined || s.skewY !== undefined) {
      data.push(parent, b.x, b.y, b.width, b.height, s.x ?? 0, s.y ?? 0, (s.scale ?? 1) * (s.scaleX ?? 1), (s.scale ?? 1) * (s.scaleY ?? 1), s.rotate ?? 0, s.skewX ?? 0, s.skewY ?? 0, s.originX ?? 0.5, s.originY ?? 0.5)
      parent = boxes.push(b)
    }
    for (const c of b.children) visit(c, parent)
  }
  for (const b of screens) visit(b, 0)
  if (!boxes.length) return
  const out = nativeUI("ui:geometry", "", data)
  boxes.forEach((b, i) => { b.matrix = out.slice(i * 16, i * 16 + 16) })
}
const visual = (b: Box): Area => b.matrix ? [b.matrix[12]!, b.matrix[13]!, b.matrix[14]!, b.matrix[15]!] : area_of(b)
function local(b: Box, x: number, y: number): [number, number] {
  const m = b.matrix
  return m ? [m[6]! * x + m[8]! * y + m[10]!, m[7]! * x + m[9]! * y + m[11]!] : [x, y]
}
function hit(b: Box, x: number, y: number): boolean {
  for (let p: Box | null = b; p; p = p.parent) {
    if (p !== b && p.parent && p.tag !== "list" && p.tag !== "input" && !p.style.clipPath && !p.hitTest) continue
    const [u, v] = local(p, x, y)
    if (p === b || !p.parent || p.tag === "list" || p.tag === "input" || p.hitTest) {
      const a = p === b || p.hitTest ? area_of(p) : window_of(p)
      if (u < a[0] || u >= a[2] || v < a[1] || v >= a[3]) return false
    }
    if (p.hitTest && !p.hitTest(pointIn(p, x, y))) return false
    if (p.style.clipPath && !nativeUI("ui:contains", "", [(u - p.x) / p.width, (v - p.y) / p.height, ...p.style.clipPath.flat()])[0]) return false
  }
  return true
}
export function controlAt(laid: Laid, at: readonly [number, number]): Box | undefined { return under(laid, at).find(b => b.control !== null) }
export function meets(laid: Laid, at: readonly [number, number]): boolean { return !!controlAt(laid, at) }

/**
 * What `paint` returns, for `host.paint`: the width and the height of the picture, then one record after the other, from back
 * to front. Lengths are pixels of the picture from its top left. A color is the number 0xRRGGBBAA. Each record begins with
 * its kind:
 *
 *   1 box      x, y, width, height, radius, width of the border, color, color of the border. The border is inside.
 *   2 text     number of the font, size, color, the y that letters stand on, how many letters, and for each one its character and its x
 *   3 picture  number of the picture, x, y, width, height, radius, opacity
 *   4 clip     x, y, width, height, radius: what follows only shows in there, until the next clip
 *   5 group    x, y, width, height, opacity: what follows is blended by itself, and then all at once onto what is behind it.
 *              Nothing in it is outside of this area. There can be GROUPS in each other.
 *   6 end      of the group that began last
 *   7 arrow    x and y of its middle, size, where it points in radians clockwise from up, color
 *   8 mark     how many numbers its records have, which follow, and then MARK_NUMBERS numbers about it: what it is over (see
 *              `Target`), how many meters above that, 1 to stay at the edge of the picture and 1 to hide behind walls, its
 *              width and height, and the room to the edge. The places in its records are beside the point that it stands on.
 *              `Stage.lay_marks` in pkg/game/marks.blood puts these records where the mark is in each picture. The marks of a
 *              screen are behind the rest of it.
 *   9 tinted   the numbers of a picture, and a color that all of its pixels are multiplied with
 *  10 effect   length including tag, absolute transform, brush, glyph pose, polygon and pixel program
 *  11 restore  end of the last effect
 *  12 blend    group followed by its blend mode
 *  13,14       push a local rectangular clip and pop it
 */
const BOX = 1, TEXT = 2, PICTURE = 3, CLIP = 4, GROUP = 5, END = 6, ARROW_RECORD = 7, MARK_RECORD = 8, TINTED = 9
export const MARK_NUMBERS = 10
/** Pixels between a mark and the edge of the picture. */
const EDGE = 24
/** Reaches over all places that something beside a point can have. */
const EVERYWHERE: Area = [-50000, -50000, 50000, 50000]

/** What `paint` writes about a mark. */
export function mark_numbers(b: Box, scale: number): number[] {
  const m = b.mark!
  return [...m.target, m.up, m.edge ? 1 : 0, m.walls ? 1 : 0, Math.round(b.width * scale), Math.round(b.height * scale), Math.round(EDGE * scale)]
}
const GROUPS = 7

/** Pixels around the button that has the focus. */
const RING = 3
/** How wide the line is that shows how far a list is scrolled. */
const TRACK = 4

const rgba = (color: string, opacity = 1): number => {
  const h = color.slice(1), all = h.length < 6 ? [...h].map(x => x + x).join("") : h
  return parseInt(all.slice(0, 6), 16) * 256 + Math.round((all.length === 8 ? parseInt(all.slice(6), 16) : 255) * opacity)
}

/** A scoped transform and brush. The variable pieces are read by read_effect in pkg/interface. */
function effect(out: number[], b: Box, scale: number, ring = false): boolean {
  const s = ring ? {} : b.style
  const g = s.gradient, shadow = s.textShadow, poly = s.clipPath ?? [], shader = s.shader ?? [], c = s.characters
  const m = b.matrix
  if (!m && !g && !shadow && !poly.length && !shader.length && !c && !s.textStrokeWidth && !s.blur && !s.distortion && !s.halftone && !s.maskImage) return false
  const start = out.length
  out.push(10, 0, m?.[0] ?? 1, m?.[1] ?? 0, m?.[2] ?? 0, m?.[3] ?? 1, (m?.[4] ?? 0) * scale, (m?.[5] ?? 0) * scale,
    b.x * scale, b.y * scale, b.width * scale, b.height * scale, poly.length, ring ? 0 : b.mask + 1, (s.blur ?? 0) * scale, (s.halftone ?? 0) * scale,
    (s.distortion ?? 0) * scale, s.shaderPhase ?? 0, g ? rgba(g[0]) : 0, g ? rgba(g[1]) : 0, g?.[2] ?? 0,
    (s.textStrokeWidth ?? 0) * scale, rgba(s.textStrokeColor ?? "#000"), shadow ? rgba(shadow.color) : 0, (shadow?.x ?? 0) * scale, (shadow?.y ?? 0) * scale, shader.length,
    c ? s.characterProgress ?? 1 : 1, c?.stagger ?? 0.6, (c?.x ?? 0) * scale, (c?.y ?? 0) * scale, c?.rotate ?? 0, c?.scale ?? 1, c?.opacity ?? 0, c && b.letters ? b.letters.codes.filter(x => x !== SPACE).length : 0)
  for (const p of poly) out.push(p[0], p[1])
  for (const [op, dest, a, z] of shader) out.push(ops.indexOf(op), regs.indexOf(dest), typeof a === "number" ? 8 : regs.indexOf(a), typeof a === "number" ? a : 0, typeof z === "number" ? 8 : regs.indexOf(z), typeof z === "number" ? z : 0)
  out[start + 1] = out.length - start
  return true
}

export function paint(laid: Laid, pointer: readonly [x: number, y: number] | null = null): number[] {
  const { scale } = laid, out: number[] = [laid.width, laid.height], all: Area = [0, 0, laid.width, laid.height]
  const at = (v: number): number => Math.round(v * scale)
  const thick = (v: number): number => v > 0 ? Math.max(1, Math.round(v * scale)) : 0
  let clip = all, round = 0, groups = 0, effects = 0
  const lifted = laid.held.lifted == null ? undefined : laid.screens.flatMap(boxes_of).find(b => b.path === laid.held.lifted)
  // How far all since the last group reaches.
  let far: Area = [Infinity, Infinity, -Infinity, -Infinity]

  const reaches = (a: Area): boolean => {
    const seen: Area = effects ? (clip === EVERYWHERE ? [-100000, -100000, 100000, 100000] : all) : both(a, clip)
    if (wide(seen) <= 0 || high(seen) <= 0) return false
    far = [Math.min(far[0], seen[0]), Math.min(far[1], seen[1]), Math.max(far[2], seen[2]), Math.max(far[3], seen[3])]
    return true
  }
  const set_clip = (a: Area, radius: number): void => {
    clip = a
    round = radius
    out.push(CLIP, a[0], a[1], Math.max(0, wide(a)), Math.max(0, high(a)), radius)
  }
  const box = (a: Area, radius: number, edge: number, color: number, edge_color: number): void => {
    if (!(color % 256) && !(edge && edge_color % 256) || !reaches(a)) return
    out.push(BOX, a[0], a[1], wide(a), high(a), Math.min(radius, wide(a) / 2, high(a) / 2), edge, color, edge_color)
  }

  const text = (b: Box, t: Letters, opacity: number): void => {
    for (const l of b.lines) {
      const x = b.x + b.pad[3] + l.x, y = b.y + b.pad[0], base = at(y + l.base)
      if (!reaches([x * scale - 2, at(y + l.y) - 2, (x + l.width) * scale + 2, at(y + l.y + l.height) + 2])) continue
      let along = x, count = -1
      for (let i = l.from; i < l.to; i++) {
        if (i === l.from || t.fonts[i] !== t.fonts[i - 1] || t.looks[i] !== t.looks[i - 1]) {
          out.push(TEXT, t.fonts[i]!.number, t.looks[i]!.size * scale, rgba(t.looks[i]!.color, opacity), base, 0)
          count = out.length - 1
        }
        if (t.codes[i] !== SPACE) {
          out.push(t.codes[i]!, along * scale)
          out[count]!++
        }
        along += t.steps[i]!
      }
    }
  }

  const draw = function draw(b: Box, outside: number): void {
    const s = b.style, own = (s.opacity ?? 1) * (b.path === laid.held.lifted && b !== lifted ? 0.35 : 1)
    if (own === 0) return
    // One thing alone needs no group.
    const blend = ["normal", "plus-lighter", "multiply", "screen"].indexOf(s.mixBlendMode ?? "normal")
    const apart = blend > 0 || own < 1 && (b.children.length > 0 || b.tag === "bar" || (b.tag === "text" || b.tag === "arrow" || b.tag === "image") && (s.backgroundColor !== undefined || s.borderWidth !== undefined))
    const opacity = apart ? 1 : own * outside, begin = out.length, before = far
    if (apart) {
      if (++groups > GROUPS) throw new Refusal(`more than ${GROUPS} boxes with an opacity are in each other, at ${told(b)}`)
      out.push(blend ? 12 : GROUP, 0, 0, 0, 0, own)
      if (blend) out.push(blend)
      far = [Infinity, Infinity, -Infinity, -Infinity]
    }
    const scoped = effect(out, b, scale)
    if (scoped) effects++
    const a: Area = [at(b.x), at(b.y), at(b.x + b.width), at(b.y + b.height)], edge = thick(s.borderWidth ?? 0), radius = (s.borderRadius ?? 0) * scale
    const background = s.backgroundColor ?? (s.gradient && !b.letters ? "#fff" : undefined)
    if (background !== undefined || edge) box(a, radius, edge, background === undefined ? 0 : rgba(background, opacity), rgba(s.borderColor ?? b.look.color, opacity))
    if (b.letters) text(b, b.letters, opacity)
    else if (b.tag === "arrow") {
      const w = b.width - b.pad[1] - b.pad[3], h = b.height - b.pad[0] - b.pad[2], x = (b.x + b.pad[3] + w / 2) * scale, y = (b.y + b.pad[0] + h / 2) * scale, size = Math.min(w, h) * scale
      if (size > 0 && reaches([x - size / 2, y - size / 2, x + size / 2, y + size / 2])) out.push(ARROW_RECORD, x, y, size, Math.PI, rgba(b.look.color, opacity))
    } else if (b.tag === "image" || b.tag === "bar" && !b.skinned) {
      const inside: Area = [at(b.x + b.pad[3]), at(b.y + b.pad[0]), at(b.x + b.width - b.pad[1]), at(b.y + b.height - b.pad[2])], inner = Math.max(0, radius - Math.max(...b.pad) * scale)
      if (b.tag === "image") {
        const picture = (a: Area, round: number): void => {
          out.push(b.tint === null ? PICTURE : TINTED, b.picture, a[0], a[1], wide(a), high(a), round, opacity)
          if (b.tint !== null) out.push(rgba(b.tint))
        }
        const round_in = Math.min(inner, wide(inside) / 2, high(inside) / 2)
        if (reaches(inside)) {
          if (!b.cut) picture(inside, round_in)
          else {
            const [left, top, w, h] = b.cut, x = wide(inside) / w, y = high(inside) / h, { width, height } = b.whole, old = clip, old_round = round
            const seen = both(clip, inside)
            if (effects) out.push(13, inside[0], inside[1], wide(inside), high(inside), round_in)
            else set_clip(seen, seen.every((v, i) => v === inside[i]) ? round_in : 0)
            picture([inside[0] - left * x, inside[1] - top * y, inside[0] + (width - left) * x, inside[1] + (height - top) * y], 0)
            effects ? out.push(14) : set_clip(old, old_round)
          }
        }
      }
      else if (b.value > 0) {
        const old = clip, old_round = round, filled: Area = [inside[0], inside[1], inside[0] + wide(inside) * b.value, inside[3]]
        const cuts = b.value < 1 && inner > 0
        if (cuts && effects) out.push(13, filled[0], filled[1], wide(filled), high(filled), 0)
        else if (cuts) set_clip(both(clip, filled), 0)
        box(cuts ? inside : filled, inner, 0, rgba(b.look.color, opacity), 0)
        if (cuts) effects ? out.push(14) : set_clip(old, old_round)
      }
    } else {
      const old = clip, old_round = round
      const cuts = b.tag === "list" || b.tag === "input"
      if (cuts) {
        const w: Area = [a[0] + edge, a[1] + edge, a[2] - edge, a[3] - edge], seen = both(clip, w)
        if (effects) out.push(13, w[0], w[1], wide(w), high(w), Math.max(0, radius - edge))
        else set_clip(seen, seen.every((v, i) => v === w[i]) ? Math.max(0, radius - edge) : 0)
      }
      for (const c of b.children) if (!c.mark) draw(c, opacity)
      if (scrolls(b) && b.scrollbar === undefined) {
        const track = (effects ? high(a) - 2 * edge : high(clip)) - 2 * TRACK, size = Math.max(TRACK * 4, track * b.height / b.long), y = b.y + TRACK + (b.height - 2 * TRACK - size / scale) * b.scrolled / (b.long - b.height)
        box([a[2] - edge - at(TRACK * 2), at(y), a[2] - edge - at(TRACK), at(y) + Math.round(size)], TRACK * scale / 2, 0, rgba(b.look.color, 0.5 * opacity), 0)
      }
      if (cuts) effects ? out.push(14) : set_clip(old, old_round)
    }
    if (scoped) { out.push(11); effects-- }
    if (apart) {
      groups--
      if (out.length === begin + 6 || far[0] === Infinity) { out.length = begin; far = before; return }
      out.splice(begin + 1, 4, far[0], far[1], wide(far), high(far))
      out.push(END)
      far = [Math.min(far[0], before[0]), Math.min(far[1], before[1]), Math.max(far[2], before[2]), Math.max(far[3], before[3])]
    }
  }

  for (const root of laid.screens) {
    for (const [m, outside] of marks_in(root)) {
      const begin = out.length
      out.push(MARK_RECORD, 0, ...mark_numbers(m, scale))
      clip = EVERYWHERE
      draw(m, outside)
      clip = all
      out[begin + 1] = out.length - begin - 2 - MARK_NUMBERS
      if (!out[begin + 1]) out.length = begin
    }
    draw(root, 1)
    each(root, b => {
      if (b.path !== laid.held.focus || !b.control || b.tells) return
      const seen = shown(b, area_of(b)), ring = thick(RING), a: Area = [at(b.x) - ring * 2, at(b.y) - ring * 2, at(b.x + b.width) + ring * 2, at(b.y + b.height) + ring * 2]
      if (!is_there(seen)) return
      const radius = (b.style.borderRadius ?? 0) * scale + ring * 2
      if (b.matrix) { effect(out, b, scale, true); effects++ }
      else set_clip([at(seen[0]) - ring * 3, at(seen[1]) - ring * 3, at(seen[2]) + ring * 3, at(seen[3]) + ring * 3], 0)
      box([a[0] - 1, a[1] - 1, a[2] + 1, a[3] + 1], radius + 1, ring + 2, 0, 0x000000a0)
      box(a, radius, ring, 0, 0xffffffff)
      if (b.matrix) { out.push(11); effects-- }
      else set_clip(all, 0)
    })
  }
  if (lifted && laid.preview !== false) {
    // What is on its way follows the mouse, or stands a bit above the slot that the keys are at.
    const over = laid.screens.flatMap(boxes_of).find(b => b.path === laid.held.focus) ?? lifted
    if (laid.preview) {
      const x = pointer ? pointer[0] / scale : over.x + over.width / 2
      const y = pointer ? pointer[1] / scale : over.y + over.height / 2
      shift(laid.preview, x, y)
      geometry([laid.preview])
      draw(laid.preview, 1)
      shift(laid.preview, -x, -y)
      return out
    }
    const dx = (pointer ? pointer[0] / scale : over.x + over.width / 2 + 10) - lifted.x - lifted.width / 2, dy = (pointer ? pointer[1] / scale : over.y + over.height / 2 - 10) - lifted.y - lifted.height / 2
    for (const c of lifted.children) { shift(c, dx, dy); draw(c, 1); shift(c, -dx, -dy) }
  }
  return out
}
function shift(b: Box, dx: number, dy: number): void { each(b, c => { c.x += dx; c.y += dy }) }

// ---------------------------------------------------------------------------------------------------------------------
// Pressing

/** What a person does. Places are pixels of the picture, and the wheel goes by those of a screen that is 1080 high. */
export type Act =
  | { readonly point: readonly [x: number, y: number] }
  | { readonly click: readonly [x: number, y: number] }
  | { readonly wheel: number; readonly at?: readonly [x: number, y: number] }
  | { readonly go: "up" | "down" | "left" | "right" | "next" | "before" | "enter" }
  /** The mouse button goes up. */
  | { readonly let_go: readonly [x: number, y: number] }
  /** Letters that are typed, and keys that change a text. */
  | { readonly type: string }
  | { readonly edit: "back" | "delete" | "left" | "right" | "home" | "end" }

const boxes_of = (root: Box): Box[] => { const out: Box[] = []; each(root, b => { out.push(b) }); return out }
/** Whether something in it hides what is behind. */
const covers = (b: Box): boolean => b.tag === "image" || b.style.gradient !== undefined && b.tag === "box" || b.style.backgroundColor !== undefined && rgba(b.style.backgroundColor) % 256 > 0

/** The boxes that show at a point of the picture, from front to back. */
function under(laid: Laid, at: readonly [number, number]): Box[] {
  const x = at[0] / laid.scale, y = at[1] / laid.scale, out: Box[] = []
  let cover: Box | null = null
  for (const root of [...laid.screens].reverse()) for (const b of boxes_of(root).reverse()) {
    if (b.decoration || b.passThrough || mark_around(b)) continue
    if (!hit(b, x, y)) continue
    // Behind something that hides the rest there is only what it is in.
    if (cover && !is_in(cover, b)) continue
    out.push(b)
    if (!cover && covers(b)) cover = b
  }
  return out
}
const is_in = (b: Box, a: Box): boolean => { for (let p = b.parent; p; p = p.parent) if (p === a) return true; return false }

/** The buttons that the focus goes through, in their order: those of the front screen that has any. */
export function buttons(laid: Laid): readonly Box[] {
  for (const root of [...laid.screens].reverse()) {
    const all = boxes_of(root).filter(b => b.control)
    if (all.length) return all.filter(b => is_there(shown(b, area_of(b), true)))
  }
  return []
}

/** Where a button is for those that are not in the same list: in the part of its list that shows. */
function place_of(b: Box, other: Box): Area {
  let a = visual(b)
  for (let p = b.parent; p; p = p.parent) {
    if (!scrolls(p)) continue
    if (is_in(other, p)) break
    const w = window_of(p), by = a[1] < w[1] ? w[1] - a[1] : a[3] > w[3] ? w[3] - a[3] : 0
    a = [a[0], a[1] + by, a[2], a[3] + by]
  }
  return a
}

/** What is as wide as a button for the keys that go up and down: the row that it is alone in, with its label, or itself. */
function row_of(all: readonly Box[], b: Box): Box {
  let row = b
  for (let p = b.parent; p?.parent && !scrolls(p); p = p.parent) {
    const at = p
    if (all.some(x => x !== b && is_in(x, at))) break
    row = p
  }
  return row
}

/** The button that a step from another one leads to. */
function step(all: readonly Box[], from: Box | undefined, way: "up" | "down" | "left" | "right" | "next" | "before"): Box | undefined {
  if (!from) return way === "up" || way === "before" ? all[all.length - 1] : all[0]
  const k = all.indexOf(from), back = way === "up" || way === "before"
  const after = all[(k + (back ? all.length - 1 : 1)) % all.length]
  if (way === "next" || way === "before") return after
  const down = way === "up" || way === "down", sign = back || way === "left" ? -1 : 1
  let best: Box | undefined, least = Infinity
  const own = down ? row_of(all, from) : from
  for (const b of all) {
    const a = [...place_of(from, b)], c = [...place_of(b, from)], i = down ? 1 : 0, o = 1 - i
    if (down) {
      const wide = row_of(all, b)
      const origin = visual(own), destination = visual(wide)
      a[0] = origin[0]; a[2] = origin[2]
      c[0] = destination[0]; c[2] = destination[2]
    }
    const ahead = ((c[i]! + c[i + 2]!) - (a[i]! + a[i + 2]!)) / 2 * sign
    if (b === from || ahead <= 0.5) continue
    const gap = sign > 0 ? c[i]! - a[i + 2]! : a[i]! - c[i + 2]!, aside = Math.max(0, c[o]! - a[o + 2]!, a[o]! - c[o + 2]!)
    // What is more to the side than ahead is not that way.
    if (gap < 0 && aside > 0 || aside > Math.max(gap, 0) + ahead) continue
    // Below something wide the first one is as good as the one in the middle.
    const beside = (c[o]! - a[o]!) * (c[o + 2]! - a[o + 2]!) <= 0 ? 0 : Math.abs((c[o]! + c[o + 2]!) - (a[o]! + a[o + 2]!))
    const far = Math.max(0, gap) + aside * 3 + beside * 0.05
    if (far < least) { best = b; least = far }
  }
  // Up and down go through all of them, round and round.
  return best ?? (down ? after : from)
}

/** Gives a button the focus and scrolls the lists around it so that it shows. */
function focused(held: Held, b: Box): Held {
  const scroll: Record<string, number> = { ...held.scroll }
  let top = b.y, bottom = b.y + b.height
  for (let p = b.parent; p; p = p.parent) {
    if (!scrolls(p)) continue
    const w = window_of(p), room = RING * 3
    const by = top - room < w[1] ? top - room - w[1] : bottom + room > w[3] ? Math.min(bottom + room - w[3], top - room - w[1]) : 0
    const now = between(p.scrolled + by, 0, p.long - p.height)
    if (now !== p.scrolled) scroll[p.path] = now
    top -= now - p.scrolled
    bottom -= now - p.scrolled
  }
  return { focus: b.path, scroll }
}

/** What comes of an act: what is held then, the button whose `press` has to run, and what to run for any control. */
export interface Pressed { readonly held: Held; readonly pressed: Box | null; readonly run: { readonly by: Box; readonly what: () => void } | null }

/** Pointer in the same coordinate system as the artwork inside a control. */
function pointIn(b: Box, x: number, y: number): ControlPoint {
  const [left, top] = local(b, x, y)
  const width = Math.max(b.width - b.pad[1] - b.pad[3], 0), height = Math.max(b.height - b.pad[0] - b.pad[2], 0)
  const dx = left - b.x - b.pad[3], dy = top - b.y - b.pad[0]
  return { x: dx, y: dy, width, height, u: dx / Math.max(width, 1), v: dy / Math.max(height, 1) }
}
function slid(b: Box, c: Control & { is: "slider" }, point: ControlPoint): number {
  const mapped = b.point ? b.point(point) : point.u
  if (!finite(mapped)) throw new Refusal(`the slider at ${b.path} needs a finite fraction from its pointer mapping`)
  const share = between(mapped, 0, 1)
  return stepped(c, c.from + (c.to - c.from) * share)
}
/** The nearest number that a slider can have. */
function stepped(c: Control & { is: "slider" }, v: number): number {
  const n = c.step > 0 ? c.from + Math.round((v - c.from) / c.step) * c.step : v
  return Number(between(n, Math.min(c.from, c.to), Math.max(c.from, c.to)).toFixed(6))
}

export function press(laid: Laid, act: Act): Pressed {
  const held = laid.held
  const none = (h: Held = held): Pressed => ({ held: h, pressed: null, run: null })
  const does = (b: Box, what: () => void, h: Held = held, pressed: Box | null = null): Pressed => ({ held: h, pressed, run: { by: b, what } })
  if ("wheel" in act) {
    const all = act.at ? under(laid, act.at) : laid.screens.flatMap(boxes_of).reverse()
    const target = act.at && all.find(b => b.control)
    if (act.at && target && target.control?.is === "control" && target.control.handlers.onWheel) {
      const wheel = target.control.handlers.onWheel, p = pointIn(target, act.at[0] / laid.scale, act.at[1] / laid.scale)
      return does(target, () => wheel({ ...p, delta: act.wheel }))
    }
    const list = all.find(scrolls)
    return none(list ? { ...held, scroll: { ...held.scroll, [list.path]: between(list.scrolled + act.wheel, 0, list.long - list.height) } } : held)
  }
  const all = buttons(laid), now = all.find(b => b.path === held.focus), c = now?.control
  if ("type" in act || "edit" in act) {
    if (!now || c?.is !== "input") return none()
    const text = [...c.value], at = held.caret ?? text.length
    const put = (next: string[], caret: number): Pressed => does(now, () => c.set(next.join("")), { ...held, caret: caret >= next.length ? null : caret })
    if ("type" in act) {
      const more = [...act.type].filter(x => x >= " " && x !== "\u007f").slice(0, Math.max(c.most - text.length, 0))
      return more.length ? put([...text.slice(0, at), ...more, ...text.slice(at)], at + more.length) : none()
    }
    switch (act.edit) {
      case "back": return at > 0 ? put([...text.slice(0, at - 1), ...text.slice(at)], at - 1) : none()
      case "delete": return at < text.length ? put([...text.slice(0, at), ...text.slice(at + 1)], at) : none()
      default: { const to = act.edit === "home" ? 0 : act.edit === "end" ? text.length : between(at + (act.edit === "left" ? -1 : 1), 0, text.length); return none({ ...held, caret: to >= text.length ? null : to }) }
    }
  }
  const { lifted: _, grab: __, ...free } = held
  /** Lets go of what was in the slot `lifted`, over `onto`. */
  const drop = (onto: Box | undefined, h: Held): Pressed => {
    const from = all.find(b => b.path === held.lifted)?.control
    return onto?.control?.is === "slot" && from?.is === "slot" && onto.path !== held.lifted ? does(onto, () => (onto.control as Control & { is: "slot" }).drop(from.id), h) : none(h)
  }
  if ("go" in act) {
    if (act.go === "enter") {
      if (!now || !c) return none(all[0] ? focused(held, all[0]) : held)
      switch (c.is) {
        case "control": return does(now, () => c.handlers.onAction?.("enter"), held, now)
        case "button": return does(now, c.press, held, now)
        case "switch": return does(now, () => c.set(!c.on), held, now)
        case "choice": return does(now, () => c.set(c.of[(c.of.indexOf(c.value) + 1) % c.of.length]), held, now)
        case "slot": return held.lifted != null ? drop(now, free) : c.holds ? none({ ...held, lifted: now.path }) : c.press ? does(now, c.press) : none()
        default: return none()
      }
    }
    const direction = act.go
    if (now && c?.is === "control" && direction !== "next" && direction !== "before" && c.handlers.directions?.includes(direction)) {
      return does(now, () => c.handlers.onAction?.(direction), held, now)
    }
    const way = act.go === "left" ? -1 : act.go === "right" ? 1 : 0
    if (now && way && c?.is === "slider") return does(now, () => c.set(stepped(c, c.value + way * (c.step || (c.to - c.from) / 20))))
    if (now && way && c?.is === "choice") { const at = c.of.indexOf(c.value) + way; return at in c.of ? does(now, () => c.set(c.of[at])) : none() }
    const { caret: ___, hover: ____, ...moved } = held
    const next = step(all, now, act.go)
    return none(next ? { ...moved, ...focused(held, next) } : held)
  }
  const at = "point" in act ? act.point : "click" in act ? act.click : act.let_go, point = (box: Box): ControlPoint => pointIn(box, at[0] / laid.scale, at[1] / laid.scale)
  const there = under(laid, at), b = there.find(b => b.control), k = b?.control
  const grabbed = held.grab == null ? undefined : laid.screens.flatMap(boxes_of).find(b => b.path === held.grab)
  const pointer = (target: Box, send: NonNullable<JSX.Control["onPointer"]>, phase: "down" | "move" | "up", h: Held): Pressed => {
    const event = { ...point(target), phase, inside: b === target, captured: phase === "down" || grabbed === target }
    return does(target, () => send(event), h, phase === "down" ? target : null)
  }
  if ("let_go" in act) {
    if (grabbed?.control?.is === "control" && grabbed.control.handlers.onPointer) return pointer(grabbed, grabbed.control.handlers.onPointer, "up", free)
    if (held.lifted != null && grabbed) return drop(b, free)
    if (grabbed?.control?.is === "slot" && grabbed.control.press && b === grabbed) return does(grabbed, grabbed.control.press, free)
    return held.grab == null ? none() : none(free)
  }
  if ("point" in act) {
    if (grabbed?.control?.is === "control" && grabbed.control.handlers.onPointer) {
      return pointer(grabbed, grabbed.control.handlers.onPointer, "move", { ...held, hover: b === grabbed ? grabbed.path : null })
    }
    if (grabbed?.control?.is === "slider") { const s = grabbed.control, v = slid(grabbed, s, point(grabbed)); return v === s.value ? none() : does(grabbed, () => s.set(v)) }
    const tip = there.find(b => b.tip !== null || b.responds)?.path, { hover: ___, ...rest } = held
    const next: Held = { ...rest, ...(tip === undefined ? {} : { hover: tip }), ...(b && held.focus !== b.path && now?.control?.is !== "input" ? { focus: b.path } : {}), ...(grabbed?.control?.is === "slot" && grabbed.control.holds && b !== grabbed ? { lifted: grabbed.path } : {}) }
    if (!grabbed && b && k?.is === "control" && k.handlers.onPointer) return pointer(b, k.handlers.onPointer, "move", next)
    return none(JSON.stringify(next) === JSON.stringify(held) ? held : next)
  }
  if (!b || !k) return none()
  const { caret: ___, ...before } = held, h: Held = { ...before, focus: b.path }
  switch (k.is) {
    case "control": return k.handlers.onPointer ? pointer(b, k.handlers.onPointer, "down", { ...h, grab: b.path }) : does(b, () => k.handlers.onAction?.("enter"), h, b)
    case "button": return does(b, k.press, h, b)
    case "switch": return does(b, () => k.set(!k.on), h, b)
    case "slider": return does(b, () => k.set(slid(b, k, point(b))), { ...h, grab: b.path }, b)
    case "choice": {
      const p = point(b)
      const index = b.point ? b.point(p) : k.of.indexOf(k.value) + (p.x + b.pad[3] < b.width / 3 ? -1 : 1)
      return index !== null && Number.isInteger(index) && index >= 0 && index < k.of.length ? does(b, () => k.set(k.of[index]), h, b) : none(h)
    }
    case "slot": return none({ ...h, grab: b.path })
    case "input": return none({ ...h, caret: null })
  }
}

/** Where each mark is. */
export type Sights = ReadonlyMap<Box, Sight>
const NO_SIGHTS: Sights = new Map()
const is_seen = (s: Sight | undefined): boolean => !s || s.seen === "shows" || s.seen === "at the edge"

/** What stands in a box, as one line. */
function words(b: Box, sights = NO_SIGHTS): string {
  if (b.dead || !is_seen(sights.get(b))) return ""
  if (b.letters) return String.fromCodePoint(...b.letters.codes).replace(/[\n\u00a0]/g, " ")
  return b.children.map(c => words(c, sights)).filter(x => x !== "").join(" ")
}

/** All that can be read on the screens, one text after the other. */
export const written = (laid: Laid, sights = NO_SIGHTS): string => laid.screens.map(b => words(b, sights)).join(" ")

/** What `find` finds each button by. */
export const buttonNames = (laid: Laid): string[] => buttons(laid).map(b => b.control!.is === "button" ? words(b) || b.name : b.name ?? words(b)).filter(n => n !== null)

/** The inputs that show, which someone can type into. */
export const inputs = (laid: Laid): Box[] => buttons(laid).filter(b => b.control!.is === "input")

/** The button that has this text or name. */
export function find(laid: Laid, text: string): Box {
  const all = buttons(laid)
  const [b, ...more] = [all.filter(b => b.name === text), all.filter(b => words(b) === text), all.filter(b => words(b).toLowerCase() === text.toLowerCase())].find(f => f.length) ?? []
  if (more.length) throw new Refusal(`${more.length + 1} buttons have the text "${text}", so it does not tell which one is meant. Each can have a name of its own`, { valid: [b!, ...more].flatMap(x => x.name ?? []), example: `<button name="${text.toLowerCase().replace(/\W+/g, "_")}_1" press={…}>` })
  if (!b) throw all.length ? unknown("button", text, all.map(b => words(b) || b.name || b.path)) : new Refusal(`there is no button "${text}", since no screen with buttons shows`)
  return b
}

// ---------------------------------------------------------------------------------------------------------------------
// For agents

const short = (t: string): string => t.length > 48 ? `${t.slice(0, 45)}...` : t
/** What to call a box in a message. */
function told(b: Box): string {
  const name = b.name ?? (b.tag === "text" || b.tag === "button" ? words(b) : "")
  return `<${b.tag}>${name ? ` "${short(name)}"` : ""} (${b.path})`
}

/** Where the letters of a text are. */
function ink(b: Box): Area {
  let left = Infinity, right = -Infinity, bottom = 0
  for (const l of b.lines) { left = Math.min(left, l.x); right = Math.max(right, l.x + l.width); bottom = l.y + l.height }
  const x = b.x + b.pad[3], y = b.y + b.pad[0]
  return left > right ? [x, y, x, y] : [x + left, y, x + right, y + bottom]
}

/** All that is on the screens, with places and sizes in pixels of a screen that is 1080 high. */
export function inspect(laid: Laid, sights = NO_SIGHTS): string {
  const out: string[] = [], n = (v: number): string => String(Math.round(v)), order = buttons(laid)
  // How far the mark moves that it is in.
  let by: readonly [number, number] = [0, 0]
  const write = (b: Box, deep: number): void => {
    if (b.mark) {
      const s = sights.get(b), over = typeof b.mark.over === "string" ? b.mark.over : `[${b.mark.over.map(v => Math.round(v * 100) / 100).join(", ")}]`
      by = s ? [s.x / laid.scale, s.y / laid.scale] : [0, 0]
      const place = is_seen(s) ? ` ${n(b.x + by[0])},${n(b.y + by[1])} ${n(b.width)}x${n(b.height)}` : ""
      out.push(`${"  ".repeat(deep)}mark${b.name ? ` ${b.name}` : ""} over ${over}${place}${s ? `, ${s.seen}` : ""}${s?.seen === "at the edge" ? `, its arrow points ${n(s.turn * 180 / Math.PI)} degrees clockwise from up` : ""}`)
      if (is_seen(s)) for (const c of b.children) write(c, deep + 1)
      by = [0, 0]
      return
    }
    const notes: string[] = [], text = b.letters ? ink(b) : null
    if (b.letters) {
      const l = b.letters.look
      notes.push(`${n(l.size)} px${l.weight === "bold" ? " bold" : ""}${l.family === "sans" ? "" : ` ${l.family}`} ${l.color}${b.lines.length > 1 ? `, ${b.lines.length} lines` : ""}`)
    }
    if (b.tag === "bar") notes.push(`${n(b.value * 100)}%`)
    if (b.control) {
      const c = b.control
      if (c.is === "slider") notes.push(`${c.value} of ${c.from} to ${c.to}`)
      if (c.is === "switch") notes.push(c.on ? "on" : "off")
      if (c.is === "slot") notes.push(`slot ${c.id}${b.path === laid.held.lifted ? ", its content is on its way" : c.holds ? "" : ", empty"}`)
      const k = order.indexOf(b)
      notes.push(k < 0 ? "no focus" : `focus ${k + 1}${b.path === laid.held.focus ? ", has it" : ""}`)
    }
    if (scrolls(b)) notes.push(`shows ${n(b.scrolled)} to ${n(b.scrolled + b.height)} of ${n(b.long)}`)
    if (b.parent) {
      const a = text ?? area_of(b), seen = shown(b, a)
      if (wide(a) > 0 && high(a) > 0 && !is_there(seen)) notes.push("out of sight")
      else if (wide(a) - wide(seen) > 1 || high(a) - high(seen) > 1) notes.push(`cut off to ${n(seen[0])},${n(seen[1])} ${n(wide(seen))}x${n(high(seen))}`)
    }
    const name = b.name ? ` ${b.name}` : "", says = b.letters ? ` "${short(words(b))}"` : ""
    out.push(b.parent ? `${"  ".repeat(deep)}${b.tag}${name}${says} ${n(b.x + by[0])},${n(b.y + by[1])} ${n(b.width)}x${n(b.height)}${notes.map(x => `, ${x}`).join("")}` : `screen${name} ${n(b.width)}x${n(b.height)}`)
    for (const c of b.children) write(c, deep + 1)
  }
  for (const root of laid.screens) write(root, 0)
  return out.join("\n")
}

/** Something that is wrong with a screen, and the sizes of the picture at which it is. */
export interface Problem { readonly what: string; readonly element: string; readonly why: string; readonly change: string; readonly at: readonly string[]; /** Whether it is about something that is not fully there, as while it fades. */ readonly faint: boolean }

export const SIZES: readonly (readonly [width: number, height: number])[] = [[1920, 1080], [1280, 720], [3440, 1440]]
/** Pixels that a text has to have at least, those from which on it counts as large, and as large when it is bold. */
const SMALLEST = 14, LARGE = 24, LARGE_BOLD = 18.66

const SIDES = ["left", "top", "right", "bottom"] as const
type Light = readonly [red: number, green: number, blue: number]
/** What may be behind a text. What the world shows is not known, so it goes from one color to another. */
type Behind = readonly [from: Light, to: Light]
const WORLD: Behind = [[0, 0, 0], [1, 1, 1]]

const light_of = (color: number): Light => [Math.floor(color / 0x1000000) / 255, Math.floor(color / 0x10000) % 256 / 255, Math.floor(color / 0x100) % 256 / 255]
const over = (top: Light, share: number, below: Light): Light => [top[0] * share + below[0] * (1 - share), top[1] * share + below[1] * (1 - share), top[2] * share + below[2] * (1 - share)]
const hex = (c: Light): string => `#${c.map(v => Math.round(v * 255).toString(16).padStart(2, "0")).join("")}`

/** As in https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio. */
function contrast(a: Light, b: Light): number {
  const bright = (c: Light): number => { const [r, g, l] = c.map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4) as [number, number, number]; return 0.2126 * r + 0.7152 * g + 0.0722 * l + 0.05 }
  const x = bright(a), y = bright(b)
  return x > y ? x / y : y / x
}

/** What is wrong with these screens on pictures of these sizes. */
export function problems(views: readonly View[], means: Means, held: Held = UNTOUCHED, sizes = SIZES): Problem[] {
  const found = new Map<string, Problem & { at: string[] }>(), still = { ...means, moves: new Moves(true) }
  for (const [width, height] of sizes) {
    const size = `${width}x${height}`
    wrongs(lay(views, width, height, still, held), (what, b, why, change, faint = false) => {
      const key = `${what} ${b.path}`, old = found.get(key)
      if (!old) found.set(key, { what, element: told(b), why, change, faint, at: [size] })
      else if (!old.at.includes(size)) old.at.push(size)
    })
  }
  return [...found.values()]
}

function wrongs(laid: Laid, add: (what: string, b: Box, why: string, change: string, faint?: boolean) => void): void {
  const n = (v: number): string => String(Math.ceil(v))
  let painted: { readonly area: Area; readonly color: number | null }[] = []
  const check_text = (b: Box, t: Letters, opacity: number): void => {
    const a = ink(b), l = t.look, looks = [...new Set(t.looks)]
    const smallest = looks.reduce((x, y) => y.size < x.size ? y : x, l)
    if (smallest.size < SMALLEST) add("small text", b, `its letters are ${smallest.size} px, and less than ${SMALLEST} px are hard to read`, `set its fontSize to ${SMALLEST} or more`)
    const missing = new Set(t.codes.filter((c, i) => c > SPACE && t.fonts[i]!.widths[c] === undefined))
    if (missing.size) add("missing letters", b, `no font has ${[...missing].map(c => `"${String.fromCodePoint(c)}"`).join(", ")}`, [...missing].some(is_foreign) ? "run `uv run tools/fonts.py GAME` in the folder of the engine, which makes a font with the letters of texts/ja.ts, zh.ts, zh_tw.ts and ko.ts" : "use other characters, or a picture")

    const room = b.width - b.pad[1] - b.pad[3], tall = b.height - b.pad[0] - b.pad[2]
    if (wide(a) > room + 0.5) add("text cut off", b, `it is ${n(wide(a))} px wide, and has a place of ${n(room)} px`, `give it ${n(wide(a) - room)} px more, or a fontSize of ${Math.floor(l.size * room / wide(a))}`)
    else if (high(a) > tall + 1) add("text cut off", b, `its ${b.lines.length === 1 ? "line is" : `${b.lines.length} lines are`} ${n(high(a))} px high, and it has a place of ${n(tall)} px`, `make it ${n(high(a) - tall)} px higher, wider, or its fontSize smaller`)
    else for (let c = b, p = b.parent; p && !is_loose(c); c = p, p = p.parent) {
      if (p.tag === "input") break
      if (p.tag !== "button" && p.tag !== "list" && p.style.backgroundColor === undefined && p.style.borderWidth === undefined) continue
      const w = window_of(p), sides = [w[0] - a[0], scrolls(p) ? 0 : w[1] - a[1], a[2] - w[2], scrolls(p) ? 0 : a[3] - w[3]], most = Math.max(...sides)
      if (most > 1) {
        const side = SIDES[sides.indexOf(most)]!
        add("text cut off", b, `it goes ${n(most)} px over the ${side} edge of ${told(p)}`, `make that ${side === "left" || side === "right" ? `${n(Math.max(0, sides[0]!) + Math.max(0, sides[2]!))} px wider` : `${n(Math.max(0, sides[1]!) + Math.max(0, sides[3]!))} px higher`}, or the text shorter or smaller`)
      }
      // A list hides what is outside of it from those around it.
      if (most > 1 || p.tag === "list") break
    }

    let behind: Behind[] = [WORLD]
    for (const { area, color } of painted) {
      if (!is_there(both(a, area))) continue
      const share = color === null ? 1 : color % 256 / 255, c = color === null ? WORLD : [light_of(color), light_of(color)] as const
      const now = behind.map((x): Behind => [over(c[0], share, x[0]), over(c[1], share, x[1])])
      const all = a[0] >= area[0] - 1 && a[1] >= area[1] - 1 && a[2] <= area[2] + 1 && a[3] <= area[3] + 1
      behind = all ? now : [...behind, ...now].slice(0, 16)
    }
    for (const look of looks) {
      const color = rgba(look.color, opacity), needs = look.size >= LARGE || look.weight === "bold" && look.size >= LARGE_BOLD ? 3 : 4.5
      for (const x of behind) {
        const has = Math.max(...x.map(c => contrast(over(light_of(color), color % 256 / 255, c), c)))
        if (has >= needs) continue
        const best = contrast([1, 1, 1], x[1]) > contrast([0, 0, 0], x[0]) ? "#ffffff" : "#000000"
        add("weak contrast", b, `its color ${look.color}${opacity < 1 ? ` at an opacity of ${opacity.toFixed(2)}` : ""} has a contrast of ${has.toFixed(1)} to ${x[0].every((v, i) => Math.abs(v - x[1][i]!) < 0.01) ? hex(x[0]) : `${hex(x[0])} and up to ${hex(x[1])}`} behind it, and needs ${needs}`,
          `make it ${best === "#ffffff" ? "lighter" : "darker"}, up to ${best}, or change what is behind it`, opacity < 1)
        break
      }
    }
  }

  const go = (b: Box, outside: number, told_out: boolean): void => {
    const s = b.style, opacity = outside * (s.opacity ?? 1)
    if (opacity === 0) return
    const paints = s.backgroundColor !== undefined && rgba(s.backgroundColor) % 256 > 0 || (s.borderWidth ?? 0) > 0
    if (b.parent && !told_out && (paints || b.tag !== "box" && b.tag !== "list")) {
      const root = area_of(root_of(b))
      let a = b.letters && !paints ? ink(b) : area_of(b)
      for (let p = b.parent; p.parent; p = p.parent) if (p.tag === "list") a = both(a, window_of(p))
      const sides = [root[0] - a[0], root[1] - a[1], a[2] - root[2], a[3] - root[3]], most = Math.max(...sides), side = SIDES[sides.indexOf(most)]!
      // A box may be larger than the screen to fill it, unless it has an edge that is to be seen.
      const fills = b.tag === "box" && !s.borderWidth && s.borderRadius === undefined && (sides[0]! >= 0 && sides[2]! >= 0 || sides[1]! >= 0 && sides[3]! >= 0)
      if (most > 1 && wide(a) > 0 && high(a) > 0 && !fills) {
        told_out = true
        add("outside the screen", b, `it goes ${n(most)} px over the ${side} edge of the screen`, `move it ${n(most)} px to the ${{ left: "right", right: "left", top: "bottom", bottom: "top" }[side]!}, or make it smaller`)
      }
    }
    if (paints && s.backgroundColor !== undefined) painted.push({ area: shown(b, area_of(b)), color: rgba(s.backgroundColor, opacity) })
    if (b.tag === "image") painted.push({ area: shown(b, area_of(b)), color: null })
    if (b.tag === "bar" && !b.skinned && b.value > 0) painted.push({ area: shown(b, [b.x, b.y, b.x + b.width * b.value, b.y + b.height]), color: rgba(b.look.color, opacity) })
    if (b.letters && b.letters.codes.length) check_text(b, b.letters, opacity)
    for (const c of b.children) {
      if (!c.mark) { go(c, opacity, told_out); continue }
      // A mark can be before anything, and is at the edge of the picture when it goes over that.
      const before = painted
      painted = []
      go(c, opacity, true)
      painted = before
    }
  }
  for (const root of laid.screens) go(root, 1, false)

  const reachable = buttons(laid), reached = new Set<Box | undefined>([reachable[0]])
  for (const b of reached) for (const way of ["up", "down", "left", "right"] as const) if (b) reached.add(step(reachable, b, way))
  const front = reachable[0] && root_of(reachable[0])
  for (const root of laid.screens) {
    const all = boxes_of(root).filter(b => b.control)
    all.forEach((b, i) => {
      if (!reached.has(b)) {
        const why = front && root !== front ? `the screen "${front.path}" is in front and has buttons too` : b.width < 1 || b.height < 1 ? `it is ${n(b.width)} by ${n(b.height)} px` : !reachable.includes(b) ? "it is out of sight" : "no arrow key leads to it"
        add("out of reach", b, `the focus can't get to it, since ${why}`, front && root !== front ? "show one of the two screens at a time" : "give it a size and a place on the screen")
      }
      for (const c of all.slice(i + 1)) {
        const common = both(shown(b, area_of(b)), shown(c, area_of(c)))
        if (wide(common) > 1 && high(common) > 1) add("buttons overlap", b, `${n(wide(common))}x${n(high(common))} px of it are also in ${told(c)}`, "move them apart, or put them into a box with a gap")
      }
    })
  }
}
