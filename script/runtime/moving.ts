/**
 * How things on the screen move and fade: a style with `transition`, `enter` or `leave` goes from one look to the next in some
 * seconds. The time is that of the frames that a game got, so it is the same in each replay.
 */
type Style = JSX.Style
type Values = Readonly<Record<string, unknown>>

/** Seconds that something takes to appear and to go when its style does not say. */
const USUAL = 0.2
const OWN = ["transition", "enter", "leave"]
/** What counts for a part of a style that one of the two looks does not have. */
const PLAIN: Values = { opacity: 1, left: 0, right: 0, top: 0, bottom: 0, margin: 0, padding: 0, borderWidth: 0, borderRadius: 0, letterSpacing: 0, gap: 0 }
const SIDES = ["left", "right", "top", "bottom"]

interface Move {
  from: Values
  to: Values
  begun: number
  seconds: number
  /** The last layout that had it. */
  lap: number
  /** The box around it, and which one of the children of that it was. */
  parent: string
  index: number
  made: JSX.Element
  leave: Values | null
  leaves: boolean
}

const plain = (s: object): Values => Object.fromEntries(Object.entries(s).filter(([k, v]) => !OWN.includes(k) && v !== undefined))
const same = (a: Values, b: Values): boolean => {
  const names = Object.keys(a)
  return names.length === Object.keys(b).length && names.every(n => a[n] === b[n] || JSON.stringify(a[n]) === JSON.stringify(b[n]))
}

const COLOR = /^#[0-9a-f]+$/i
const parts = (color: string): number[] => {
  const h = color.slice(1), all = h.length < 6 ? [...h].map(x => x + x).join("") : h
  return [0, 2, 4, 6].map(i => (i < all.length ? parseInt(all.slice(i, i + 2), 16) : 255))
}
/** What is a share of the way from one value to another. Words, such as those of `alignItems`, change at once. */
function between(a: unknown, b: unknown, k: number): unknown {
  if (typeof a === "number" && typeof b === "number") return a + (b - a) * k
  if (typeof a === "string" && typeof b === "string") {
    if (a.endsWith("%") && b.endsWith("%")) return `${parseFloat(a) + (parseFloat(b) - parseFloat(a)) * k}%`
    if (COLOR.test(a) && COLOR.test(b)) { const to = parts(b); return `#${parts(a).map((x, i) => Math.round(x + (to[i]! - x) * k).toString(16).padStart(2, "0")).join("")}` }
  }
  if (Array.isArray(a) && Array.isArray(b) && a.length === b.length) return a.map((x, i) => between(x, b[i], k))
  return b
}

export class Moves {
  /** Seconds since the screens began. */
  private now = 0
  private lap = 0
  private readonly all = new Map<string, Move>()

  pass(seconds: number): void { this.now += seconds }
  /** Whether something is on its way, so that the next frame shows another look. */
  get busy(): boolean { for (const m of this.all.values()) if (this.now < m.begun + m.seconds || m.leaves) return true; return false }
  /** Whether nothing that can move shows. */
  get rest(): boolean { return this.all.size === 0 }
  begin(): void { this.lap++ }
  /** Forgets what the last layout did not have, but for what still leaves. */
  end(): void { for (const [path, m] of this.all) if (m.lap !== this.lap) this.all.delete(path) }

  private look(m: Move): Style {
    const t = m.seconds > 0 ? Math.min(Math.max((this.now - m.begun) / m.seconds, 0), 1) : 1
    if (t >= 1 && !m.leaves) return m.to as Style
    const k = 1 - (1 - t) ** 3, out: Record<string, unknown> = { ...m.to }
    for (const n of new Set([...Object.keys(m.from), ...Object.keys(m.to)])) {
      const a = m.from[n] ?? PLAIN[n], b = m.to[n] ?? PLAIN[n]
      if (a !== undefined && b !== undefined) out[n] = between(a, b, k)
    }
    if (out["position"] === undefined && SIDES.some(s => s in out)) out["position"] = "relative"
    return out as Style
  }

  /** The style that a box has now. */
  style(path: string, parent: string, index: number, made: JSX.Element, s: Style): Style {
    if (s.transition === undefined && !s.enter && !s.leave) return s
    const to = plain(s), leave = s.leave ? plain(s.leave) : null, seconds = s.transition ?? USUAL
    const old = this.all.get(path)
    let m: Move
    if (!old) m = { from: s.enter ? { ...to, ...plain(s.enter) } : to, to, begun: s.enter ? this.now : this.now - seconds, seconds, lap: this.lap, parent, index, made, leave, leaves: false }
    else if (old.leaves || !same(old.to, to)) m = { ...old, from: this.look(old) as Values, to, begun: this.now, seconds: s.transition ?? (old.leaves ? USUAL : 0), leaves: false }
    else m = old
    this.all.set(path, { ...m, lap: this.lap, parent, index, made, leave })
    return this.look(m)
  }

  /** What was in a box, is gone from it, and still leaves, with its look now. */
  gone(parent: string): { path: string; index: number; made: JSX.Element; style: Style }[] {
    const out: { path: string; index: number; made: JSX.Element; style: Style }[] = []
    for (const [path, m] of this.all) {
      if (m.parent !== parent || m.lap === this.lap || !m.leave) continue
      const now: Move = m.leaves ? m : { ...m, from: this.look(m) as Values, to: { ...m.to, ...m.leave }, begun: this.now, leaves: true, seconds: m.seconds || USUAL }
      if (this.now >= now.begun + now.seconds) continue
      this.all.set(path, { ...now, lap: this.lap })
      out.push({ path, index: m.index, made: m.made, style: this.look(now) })
    }
    return out
  }
  /** The names of the screens whose outermost element can leave. */
  screens(): string[] { return [...new Set([...this.all.values()].filter(m => m.leave && !m.parent.includes("/")).map(m => m.parent))] }
}
