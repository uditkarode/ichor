/** JSX bindings for pkg/animation. Only changed targets send tracks. A whole frame normally sends a batch id and a time. */
import { Refusal } from "./refusal.js"

type Values = Record<string, unknown>
type Props = JSX.MotionProps & { readonly focused?: JSX.Style }
export const nativeUI = (globalThis as unknown as { ask: (what: string, text: string, data: number[]) => number[] }).ask
const PAINT_ONLY = new Set(["x", "y", "scale", "scaleX", "scaleY", "originX", "originY", "rotate", "skewX", "skewY",
  "opacity", "backgroundColor", "borderColor", "borderRadius", "blur", "halftone", "distortion", "shaderPhase", "characterProgress", "textStrokeWidth", "textStrokeColor", "clipPath"])
const PLAIN: Values = { opacity: 1, left: 0, right: 0, top: 0, bottom: 0, margin: 0, padding: 0, borderWidth: 0, borderRadius: 0, letterSpacing: 0, gap: 0,
  x: 0, y: 0, rotate: 0, scale: 1, scaleX: 1, scaleY: 1, skewX: 0, skewY: 0, originX: 0.5, originY: 0.5, blur: 0, distortion: 0, halftone: 0, shaderPhase: 0, characterProgress: 1, textStrokeWidth: 0 }
export const easings = ["cubic", "linear", "easeIn", "easeOut", "easeInOut", "backIn", "backOut", "custom", "circIn", "circOut"]
export const isFrames = (name: string, v: unknown): v is unknown[] => Array.isArray(v) && !["margin", "padding", "gradient", "shader"].includes(name) && (name !== "clipPath" || v[0] === null || Array.isArray(v[0]?.[0]))
const plain = (s: object): Values => Object.fromEntries(Object.entries(s).filter(([k, v]) => !["transition", "enter", "leave"].includes(k) && v !== undefined))
const same = (a: unknown, b: unknown): boolean => a === b || typeof a === "object" && typeof b === "object" && JSON.stringify(a) === JSON.stringify(b)
const last = (k: string, v: unknown): unknown => isFrames(k, v) ? v.at(-1) : v

interface Channel {
  name: string
  data: number[]
  set: (x: number) => void
  running: boolean
}
interface Move {
  parent: string
  index: number
  lap: number
  made: JSX.Element
  look: Values
  target: Values
  exit: JSX.MotionTarget | null
  transition: JSX.Transition
  leaving: boolean
  channels: Channel[]
}
interface Labels { initial?: string | false; animate?: string; delay?: number | JSX.Stagger; stagger?: number }
const resolve = (p: Props, v: JSX.MotionTarget | string | false | undefined): JSX.MotionTarget | undefined => typeof v === "string" ? p.variants?.[v] : v || undefined

const numberOf = (v: unknown): number => {
  if (typeof v === "number") return v
  const s = String(v)
  if (!s.startsWith("#")) return parseFloat(s)
  const h = s.slice(1), all = h.length < 6 ? [...h].map(x => x + x).join("") : h
  return parseInt(all.length === 6 ? all + "ff" : all, 16)
}
const distance = (d: JSX.Stagger, i: number, count: number): number => i - (typeof d.from === "number" ? d.from : d.from === "last" ? count - 1 : d.from === "center" ? (count - 1) / 2 : 0)

/** Encode each component once on a new target. Time, easing, color and spring calculations live in Blood. */
function channels(m: Move, name: string, frames: unknown[], t: JSX.Timing, now: number, total: number, inherited: Labels, set: (value: unknown) => void): void {
  const first = frames[0]
  if (Array.isArray(first) && frames.every(f => Array.isArray(f) && f.length === first.length)) {
    const a = first.slice()
    set(a)
    for (let i = 0; i < a.length; i++) channels(m, name, frames.map(f => (f as unknown[])[i]), t, now, total, inherited, v => { a[i] = v })
    return
  }
  const color = typeof first === "string" && first.startsWith("#"), percent = typeof first === "string" && first.endsWith("%")
  if (!frames.every(f => color ? typeof f === "string" && f.startsWith("#") : percent ? typeof f === "string" && f.endsWith("%") : typeof f === "number") || frames.every(f => f === first)) { set(frames.at(-1)); return }
  const spring = t.type === "spring", ease = t.ease ?? "cubic", curve = typeof ease === "string" ? [0, 0, 1, 1] : ease
  const d = typeof t.delay === "object" ? t.delay : typeof inherited.delay === "object" ? inherited.delay : undefined
  const delay = (typeof t.delay === "number" ? t.delay : 0) + (typeof inherited.delay === "number" ? inherited.delay : 0) + (d?.startDelay ?? 0)
  const data = [now, t.duration ?? (spring ? -1 : 0.3), delay, t.repeat === Infinity ? -1 : t.repeat ?? 0, t.repeatDelay ?? 0,
    t.repeatType === "reverse" ? 1 : t.repeatType === "mirror" ? 2 : 0, spring ? t.stiffness ?? 100 : 0, t.damping ?? 10, t.mass ?? 1, t.velocity ?? 0,
    typeof ease === "string" ? easings.indexOf(ease) : 7, ...curve, d ? distance(d, m.index, total) : m.index, d?.step ?? inherited.stagger ?? 0, frames.length, color ? 1 : 0]
  if (t.times && t.times.length !== frames.length) throw new Refusal(`transition.times needs one time for each of the ${frames.length} keyframes of ${name}`)
  frames.forEach((v, i) => data.push(t.times?.[i] ?? i / (frames.length - 1), numberOf(v)))
  m.channels.push({ name, data, running: true, set: x => set(color ? "#" + x.toString(16).padStart(8, "0") : percent ? x + "%" : name === "opacity" ? Math.max(0, Math.min(1, x)) : x) })
}

const placed = (s: Values): JSX.Style => s["position"] === undefined && ["left", "right", "top", "bottom"].some(k => k in s)
  ? { ...s, position: "relative" } as JSX.Style : s as JSX.Style

let serial = 0
export class Moves {
  now = 0
  private readonly still: boolean
  constructor(still = false) { this.still = still }
  private lap = 0
  private readonly all = new Map<string, Move>()
  private readonly labels = new Map<string, Labels>()
  private batch = 0
  private active: Channel[] = []
  private tapped: string | null = null
  private until = 0
  private ended = false

  tap(path: string): void { this.tapped = path; this.until = this.now + 0.11 }
  pressed(path: string): boolean { return this.tapped === path }
  pass(seconds: number): void {
    this.now += seconds
    this.ended = this.tapped !== null && this.now >= this.until
    if (this.ended) this.tapped = null
    if (!this.batch) {
      this.active.length = 0
      for (const m of this.all.values()) for (const c of m.channels) if (c.running) this.active.push(c)
    }
    if (!this.active.length) return
    const id = this.batch || ++serial
    this.batch = this.sample(this.active, id, this.batch !== 0) ? id : 0
  }
  private sample(all: Channel[], id: number, cached: boolean): boolean {
    const saved = cached ? nativeUI("ui:sample", "", [id, this.now]) : []
    const out = saved.length ? saved : nativeUI("ui:sample", "", [id, this.now, ...all.flatMap(c => c.data)])
    if (out.length !== all.length * 2) throw new Refusal("invalid UI animation tracks")
    let running = true
    for (let i = 0; i < all.length; i++) {
      const c = all[i]!
      c.running = out[i * 2] === 1
      if (!c.running) { running = false; this.ended = true }
      c.set(out[i * 2 + 1]!)
    }
    return running
  }
  get busy(): boolean {
    if (this.ended || this.tapped !== null || this.batch) return true
    for (const m of this.all.values()) if (m.leaving || m.channels.some(c => c.running)) return true
    return false
  }
  /** A stable batch of visual properties needs no flex layout or text shaping. */
  get paintOnly(): boolean {
    return this.batch !== 0 && this.tapped === null && !this.ended && this.active.every(c => PAINT_ONLY.has(c.name))
  }
  current(path: string): JSX.Style | undefined { return this.all.get(path)?.look as JSX.Style | undefined }
  /** Preserve descendant poses while an exiting subtree is still painted, without keeping input handlers live. */
  freeze(path: string): JSX.Style | undefined {
    const m = this.all.get(path)
    if (!m) return undefined
    if (m.channels.length) { m.channels = []; this.batch = 0 }
    m.lap = this.lap
    return m.look as JSX.Style
  }

  get rest(): boolean { return this.all.size === 0 }
  begin(): void { this.lap++; this.labels.clear() }
  end(): void { for (const [path, m] of this.all) if (m.lap !== this.lap) { this.all.delete(path); this.batch = 0 } }

  private change(m: Move, to: Values, transition: JSX.Transition, total: number, parent: Labels, first: boolean): void {
    const fresh: Channel[] = []
    for (const k of new Set([...Object.keys(m.target), ...Object.keys(to), ...Object.keys(m.look)])) {
      const v = to[k] ?? PLAIN[k], a = m.look[k] ?? PLAIN[k]
      if (!first && same(m.target[k], to[k])) continue
      this.batch = 0
      m.channels = m.channels.filter(c => c.name !== k)
      if (v === undefined) { delete m.look[k]; continue }
      const frames = isFrames(k, v) ? v.map(f => f ?? a) : [a, v]
      const timing = transition[k as JSX.Animated] ?? transition.default
      const start = m.channels.length
      const options = timing ? { ...transition, ...timing } : transition
      channels(m, k, frames, m.leaving ? { ...options, repeat: 0 } : options, this.now, total, parent, x => { m.look[k] = x })
      fresh.push(...m.channels.slice(start))
    }
    if (fresh.length) this.sample(fresh, -1, false)
    m.target = to
  }

  style(path: string, parent: string, index: number, total: number, made: JSX.Element, s: JSX.Style, p: Props, focus: boolean, hover: boolean): JSX.Style {
    const up = this.labels.get(parent) ?? {}
    const start = p.initial ?? up.initial, end = p.animate ?? up.animate
    const target = resolve(p, end), initial = resolve(p, start), exit = resolve(p, p.exit) ?? s.leave
    const tap = this.tapped === path ? resolve(p, p.whileTap) : undefined
    const over = hover ? resolve(p, p.whileHover) : undefined
    const at = focus ? resolve(p, p.whileFocus) : undefined
    const modern = p.transition || target || initial || p.exit || p.whileFocus || p.whileHover || p.whileTap
    const t = tap?.transition ?? over?.transition ?? at?.transition ?? target?.transition ?? p.transition
    const label = this.tapped === path && typeof p.whileTap === "string" ? p.whileTap
      : hover && typeof p.whileHover === "string" ? p.whileHover
      : focus && typeof p.whileFocus === "string" ? p.whileFocus : typeof end === "string" ? end : undefined
    if (typeof start === "string" || start === false || label !== undefined || t?.delayChildren !== undefined || t?.staggerChildren !== undefined) {
      const labels: Labels = {}
      if (typeof start === "string" || start === false) labels.initial = start
      if (label !== undefined) labels.animate = label
      if (t?.delayChildren !== undefined) labels.delay = t.delayChildren
      if (t?.staggerChildren !== undefined) labels.stagger = t.staggerChildren
      this.labels.set(path, labels)
    }
    if (!modern && s.transition === undefined && !s.enter && !exit) return focus && p.focused ? { ...s, ...p.focused } : s
    const to = plain({ ...s, ...target, ...(focus ? p.focused : undefined), ...at, ...over, ...tap })
    if (this.still) {
      for (const k in to) to[k] = last(k, to[k])
      return to as JSX.Style
    }
    const old = this.all.get(path)
    const timing = t ?? { duration: s.transition ?? (modern ? 0.3 : old && !old.leaving ? 0 : 0.2) }
    const m: Move = old ?? { parent, index, lap: this.lap, made, target: {}, look: {}, transition: timing, exit: null, leaving: false, channels: [] }
    if (!old) {
      this.all.set(path, m)
      const from = plain({ ...s, ...s.enter, ...initial })
      for (const [k, v] of Object.entries(to)) {
        m.look[k] = start === false ? last(k, v) : PLAIN[k] ?? last(k, v)
      }
      if (start !== false) for (const [k, v] of Object.entries(from)) m.look[k] = last(k, v)
    }
    m.made = made; m.index = index; m.lap = this.lap; m.exit = (exit ?? null) as JSX.MotionTarget | null
    m.transition = t ?? { duration: s.transition ?? (modern ? 0.3 : 0.2) }
    if (!old && start === false) m.target = to
    else if (!old || m.leaving || !same(m.target, to)) this.change(m, to, timing, total, old ? {} : up, !old)
    m.leaving = false
    return placed(m.look)
  }

  gone(parent: string): { path: string; index: number; made: JSX.Element; style: JSX.Style }[] {
    const out: { path: string; index: number; made: JSX.Element; style: JSX.Style }[] = []
    for (const [path, m] of this.all) {
      if (m.parent !== parent || m.lap === this.lap || !m.exit) continue
      if (!m.leaving) {
        m.leaving = true
        this.change(m, { ...m.look, ...plain(m.exit) }, { ...m.transition, ...m.exit.transition, repeat: 0 }, 1, {}, true)
      }
      if (!m.channels.some(c => c.running)) continue
      m.lap = this.lap
      out.push({ path, index: m.index, made: m.made, style: placed(m.look) })
    }
    return out
  }
  screens(): string[] { return [...new Set([...this.all.values()].filter(m => m.exit && !m.parent.includes("/")).map(m => m.parent))] }
}
