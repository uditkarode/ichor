/** What players who play by themselves over many seeds find out about a place: mistakes that a player runs into, and how it feels. */
import { Bot, TICK } from "./bot.js"
import type { Files, PlaceDef, TestDef } from "./defs.js"
import { feel } from "./feel.js"
import { host } from "./host.js"
import type { V3 } from "./host.js"
import { Player, SKILLS } from "./player.js"
import type { Trouble } from "./player.js"
import { Screens } from "./screens.js"
import { told } from "./trace.js"
import type { Told } from "./trace.js"
import { add, distance, turned } from "./vec.js"
import type { World } from "./world.js"

/** A way to the goal that is known to work: a test, or what one of the bots did. */
interface Way {
  name: string
  def: TestDef
  ticks: number
  /** The things that it uses, in their order. */
  needs: string[]
  /** The state at its end. */
  end: Record<string, string>
  /** Whose way it is: a test, or the player with this seed, of whose steps these are needed. */
  from: { test: string } | { seed: number; steps: number[] }
}
/** A way as text, for another process. */
export type WayTold = Omit<Way, "def">
/** What some of the players found, for another process. */
export interface PlayersTold { ran: Ran[]; went: string[]; used: string[]; rules: string[]; speeds: Player["speeds"] }

/**
 * strong: someone who knows the way to the goal goes there. weak: the same for someone who is slow, slips and throws badly.
 * strays: someone who knows the way does odd things at some moment, and then goes on. explores: someone who knows nothing
 * explores and does odd things, and then is told the way.
 */
type Sort = "strong" | "weak" | "strays" | "explores"
/** What each seed is, in turns. */
const SORTS: readonly Sort[] = ["strays", "explores", "strong", "strays", "explores", "weak"]

/** Each sort in words. */
const WHO: Record<Sort, string> = { strong: "someone good who goes the known way", weak: "someone slow and clumsy who goes the known way", strays: "someone who leaves the known way for a while", explores: "someone who explores" }

interface Ran {
  seed: number
  sort: Sort
  end: "won" | "lost" | "left" | "stuck" | "time"
  ending: string
  /** Where the player was at the end. */
  at: V3
  /** The first step of the test that did not work. */
  fails: string
  ticks: number
  troubles: (Trouble & { told: Told | null })[]
  quiet: number
}

const SECOND = Math.round(1 / TICK)
/** Seeds that are tried for a way to the goal when no test has one. */
const TRIES = 8
/** Mistakes in one answer. The rest is counted. */
const MOST = 12
/** Meters between two spots of the same mistake that are told by themselves. */
const APART = 6
/** Seconds that someone does odd things for. */
const ODD = [4, 20] as const
/** Seconds that someone who does not get to the goal by the known way looks for another one. */
const LOOKS = 25

const rounded = (x: number): number => Math.round(x * 10) / 10

/** Someone who plays a test as `try` does, and notes what they use. */
class Noting extends Bot {
  readonly needs: string[] = []
  override use(name: string): void { super.use(name); if (!this.needs.includes(name)) this.needs.push(name) }
}

export class Bots {
  private readonly files: Files
  private readonly def: PlaceDef
  private readonly place: string
  private readonly begin: (seed: number) => World
  /** How long someone explores. */
  private readonly seconds: number
  private readonly ways: Way[] = []
  private readonly ran: Ran[] = []
  private readonly went = new Set<string>()
  private readonly used = new Set<string>()
  private readonly rules = new Set<string>()
  private readonly speeds: Player["speeds"] = { walk: [], run: [], sneak: [] }
  /** Who plays now, for a run that ends in the middle. */
  private now: Player | null = null

  constructor(files: Files, place: string, begin: (seed: number) => World, seconds: number) {
    this.files = files
    this.place = place
    this.def = files.places.get(place)!
    this.begin = begin
    this.seconds = seconds
  }

  // --- Ways to the goal

  /** Whether the game is won, or went on from a place that has no goal of its own. */
  private reached(w: World): boolean { return w.s.stage === "won" || (!this.def.goal && w.s.next !== null) }
  /** Finds ways to the goal: the tests that get there without help, or else what a bot does that gets there. */
  prepare(known?: readonly WayTold[]): void {
    for (const w of known ?? []) {
      const steps = "seed" in w.from ? this.explorer(w.from.seed).steps : []
      this.ways.push({ ...w, def: "test" in w.from ? this.files.tests.get(w.from.test)! : through(this.place, w.from.steps.map(i => steps[i]!)) })
    }
    if (known) return
    for (const [name, def] of this.files.tests) {
      if (def.place !== this.place) continue
      const w = this.begin(1)
      const bot = new Noting(w, this.files, def, new Screens(this.files))
      try { def.play({ bot, world: w.face, player: w.playerFace, expect() {} }) } catch { /* `try` tells about it. */ }
      this.note(w)
      if (this.reached(w) && !w.meddled) this.ways.push({ name: `the test ${name}`, def, ticks: bot.ticks, needs: bot.needs, end: state(w), from: { test: name } })
    }
    for (let seed = 1; seed <= TRIES && !this.ways.length; seed++) this.find(seed)
  }
  private player(seed: number, sort: Sort, needs: readonly string[]): Player {
    return (this.now = new Player(this.begin(seed), this.files, new Screens(this.files), seed, sort === "weak" ? SKILLS.weak : SKILLS.strong, needs))
  }
  /** Someone who looks for the goal alone. */
  private explorer(seed: number): Player {
    const p = this.player(seed, "strong", [])
    p.play(this.seconds * 2 * SECOND, () => p.explore(this.seconds * 2, 0))
    return p
  }
  private find(seed: number): void {
    const p = this.explorer(seed)
    if (!this.reached(p.w)) return
    const all = p.steps
    let steps = all.map((_, i) => i)
    const wins = (some: readonly number[], most: number): Player | null => {
      const q = this.player(1, "strong", [])
      q.play(most, () => q.playThrough(through(this.place, some.map(i => all[i]!))))
      return this.reached(q.w) ? q : null
    }
    let best = wins(steps, p.ticks * 2)
    if (!best) return
    for (let i = steps.length - 2; i >= 0; i--) {
      const less = steps.filter((_, k) => k !== i)
      const q = wins(less, best.ticks + SECOND)
      if (q) { steps = less; best = q }
    }
    this.ways.push({ name: "a bot", def: through(this.place, steps.map(i => all[i]!)), ticks: best.ticks, needs: [...best.used], end: state(best.w), from: { seed, steps } })
  }

  // --- More processes

  ways_told(): [number, WayTold[]] { return [this.seconds, this.ways.map(({ def: _, ...w }) => w)] }
  told(): PlayersTold { return { ran: this.ran, went: [...this.went], used: [...this.used], rules: [...this.rules], speeds: this.speeds } }
  add(of: PlayersTold): void {
    this.ran.push(...of.ran)
    for (const a of of.went) this.went.add(a)
    for (const u of of.used) this.used.add(u)
    for (const r of of.rules) this.rules.add(r)
    for (const k of ["walk", "run", "sneak"] as const) this.speeds[k].push(...of.speeds[k])
  }

  // --- Runs

  /** One run. All of it follows from the seed. Returns who played. */
  run(seed: number): Player {
    const { p, sort, way, turned } = this.go(seed, 0)
    const { w, troubles } = p
    // Before the button of the last screen begins the place anew.
    const { stage, ending } = w.s
    const won = this.reached(w)
    const stuck = troubles.some(t => t.what === "stuck")
    if (way && stage === "play" && !w.s.next && !stuck && !troubles.some(t => t.what === "error" && !t.why)) {
      const lost = this.why(p, way, turned)
      if (lost.sure || !this.isLuck(seed)) troubles.push(lost.trouble)
    }
    this.now = p
    if (stage !== "play") p.epilogue()
    this.note(w, p)
    this.ran.push({
      seed, sort, ending, at: [...w.s.player.at], fails: p.failed[0] ? `${p.failed[0].step}: ${p.failed[0].why}` : "", ticks: p.ticks, quiet: quiet(p),
      end: won ? "won" : stage === "lost" ? "lost" : w.s.next ? "left" : stuck ? "stuck" : "time",
      troubles: troubles.map(t => ({ ...t, told: t.error === undefined ? null : told(t.error) })),
    })
    return p
  }
  /** `again` is another turn of chance for what comes after the odd deeds. `turned` is the tick of that. */
  private go(seed: number, again: number): { p: Player; sort: Sort; way: Way | null; turned: number } {
    const sort: Sort = this.ways.length ? SORTS[(seed - 1) % SORTS.length]! : "explores"
    const way = this.ways.length ? this.ways[seed % this.ways.length]! : null
    const p = this.player(seed, sort, way?.needs ?? [])
    let turned = 0
    if (sort === "explores") {
      p.play(this.seconds * SECOND, () => p.explore(this.seconds, 0.5))
      turned = p.ticks
      if (again) p.reseed(seed + again * 1009)
    }
    if (!way || p.isOver) { this.close(p); return { p, sort, way, turned } }
    if (sort === "strays") {
      const long = ODD[0] + (ODD[1] - ODD[0]) * p.toss()
      p.strays(Math.floor(p.toss() * way.ticks), long, () => { turned = p.ticks; if (again) p.reseed(seed + again * 1009) })
    }
    const long = way.ticks * 2 + (ODD[1] + 20) * SECOND
    p.play(long, () => p.playThrough(way.def))
    // What was used the other way round, such as a door that is shut now, is right again the second time.
    if (!p.isOver && !this.why(p, way, turned).sure) p.play(long, () => p.playThrough(way.def))
    if (!p.isOver) p.play(LOOKS * SECOND, () => p.explore(LOOKS, 0))
    this.close(p)
    return { p, sort, way, turned }
  }
  private close(p: Player): void { if (!p.isOver) p.checkShut() }
  /** Whether someone else gets to the goal from the same moment on. */
  private isLuck(seed: number): boolean { return [1, 2].some(k => this.reached(this.go(seed, k).p.w)) }

  /** Why the goal is not reached any more. It is sure when something that the way needs is out of reach. */
  private why(p: Player, way: Way, turned: number): { sure: boolean; trouble: Trouble } {
    const { w } = p
    for (const name of way.needs) {
      const why = away(p, name)
      if (!why || (w.thing(name)?.gone && way.end[name] === "gone")) continue
      const lay = p.rested.get(name)
      return { sure: p.failed.some(f => f.thing === name), trouble: { what: "lost", why: `the goal can't be reached any more: ${why}`, key: `lost ${name}`, tick: lay?.tick ?? turned, at: lay?.at ?? w.thing(name)?.at ?? w.s.player.at } }
    }
    const first = p.failed[0]
    const now = state(w)
    const other = Object.keys(way.end).filter(k => way.end[k] !== now[k]).slice(0, 4).map(k => `${k} is ${now[k]} and not ${way.end[k]}`)
    const why = first ? `${first.step}: ${first.why}` : other.length ? other.join(", ") : "what worked before does not work now"
    return { sure: false, trouble: { what: "lost", why: `the goal can't be reached any more by ${way.name}: ${why}`, key: `lost ${why.replace(/[\d.]+/g, "")}`, tick: turned, at: [...w.s.player.at] } }
  }

  private note(w: World, p?: Player): void {
    for (const r of w.ran) this.rules.add(r)
    if (!p) return
    for (const a of p.went) this.went.add(a)
    for (const u of p.used) this.used.add(u)
    for (const k of ["walk", "run", "sneak"] as const) this.speeds[k].push(...p.speeds[k])
  }
  /** Notes a run that a rule ended which never ends itself. */
  broke(seed: number, wrong: Told): void {
    const p = this.now!
    this.note(p.w, p)
    const trouble = { what: "error" as const, why: "", key: `${wrong.why} ${wrong.at?.split(":")[0] ?? ""}`, tick: p.ticks, at: p.w.s.player.at, told: wrong }
    this.ran.push({ seed, sort: "explores", end: "stuck", ending: "", at: [...p.w.s.player.at], fails: "", ticks: p.ticks, quiet: 0, troubles: [trouble] })
  }

  // --- The answer

  /** `wanted` is how many should have played, or 0 where someone asked for a number. */
  answer(wanted: number): object {
    const { ran, def } = this
    ran.sort((a, b) => a.seed - b.seed)
    const note = ran.length < wanted && ran.length > 0 ? `a tick of this place takes long, so there was time for ${ran.length} players only. More play with runs=${wanted}` : ""
    const all = new Map<string, { t: Ran["troubles"][number]; seed: number; runs: number; spots: V3[] }>()
    for (const r of ran) for (const t of r.troubles) {
      const had = all.get(t.key)
      if (!had) { all.set(t.key, { t, seed: r.seed, runs: 1, spots: [t.at] }); continue }
      had.runs++
      if (had.spots.every(s => distance(s, t.at) > APART)) had.spots.push(t.at)
      if (t.tick < had.t.tick) { had.t = t; had.seed = r.seed }
    }
    const spot = (at: V3): string => `${w.map.areaOf(at) ?? "no area"} [${at.map(rounded).join(", ")}]`
    const again = (seed: number, second: number): string => `ichor do replay bots${this.files.places.size > 1 ? ` place=${this.place}` : ""} seed=${seed} at=${rounded(second)}${this.seconds === 60 ? "" : ` seconds=${this.seconds}`}`
    const w = this.begin(1)
    const order = ["error", "fell", "stuck", "lost"]
    const findings: object[] = [...all.values()].sort((a, b) => order.indexOf(a.t.what) - order.indexOf(b.t.what) || b.runs - a.runs).map(({ t, seed, runs, spots }) => ({
      what: t.what === "lost" ? "lost goal" : t.what, why: t.told ? `${t.why ? `${t.why}: ` : ""}${t.told.why}` : t.why, ...(t.told?.at ? { at: t.told.at } : {}), ...(t.told?.valid ? { valid: t.told.valid } : {}), ...(t.told?.example ? { example: t.told.example } : {}),
      where: spot(t.at), ...(t.what === "fell" && spots.length > 1 ? { also: spots.filter(s => distance(s, t.at) > APART).slice(0, 3).map(spot) } : {}), runs, seed, second: rounded(t.tick * TICK),
      replay: again(seed, t.tick * TICK + 1),
    }))
    const won = ran.filter(r => r.end === "won")
    const lost = ran.filter(r => r.end === "lost")
    // The first to lose in each area, for whoever wants to look at how that went.
    const losses = lost.filter((r, i) => lost.findIndex(o => w.map.areaOf(o.at) === w.map.areaOf(r.at) && o.ending === r.ending) === i).slice(0, 4).map(r => ({
      where: spot(r.at), second: rounded(r.ticks * TICK), ...(r.ending ? { ending: r.ending } : {}), who: WHO[r.sort], runs: lost.filter(o => w.map.areaOf(o.at) === w.map.areaOf(r.at) && o.ending === r.ending).length,
      replay: again(r.seed, Math.max(r.ticks * TICK - 5, 0)),
    }))
    const endings = [...new Set(lost.map(r => r.ending))].slice(0, 3)
    const strong = ran.filter(r => r.sort === "strong" && r.end !== "stuck")
    if (def.goal && !this.ways.length && !won.length) findings.push({ what: "goal", why: `no test and none of ${ran.length} bots reaches the goal${lost.length ? `. ${lost.length} lose: ${endings.join(" / ")}` : ""}`, at: `places/${this.place}.ts`, example: "write a test that reaches the goal, and the bots start from it" })
    else if (strong.length > 1 && !strong.some(r => r.end === "won")) {
      const whys = [...new Set(strong.map(r => (r.end === "lost" ? r.ending : r.fails)).filter(x => x))].slice(0, 3)
      findings.push({ what: "goal", why: `${this.ways[0]!.name} reaches the goal with the seed 1 only: none of ${strong.length} players who do the same with other seeds get there${whys.length ? `. ${whys.join(" / ")}` : ""}` })
    }
    const part = (sort: Sort): number | undefined => { const some = ran.filter(r => r.sort === sort); return some.length > 1 && this.ways.length ? some.filter(r => r.end === "lost").length / some.length : undefined }
    const [strongLose, weakLose] = [part("strong"), part("weak")]
    const times = strong.filter(r => r.end === "won").map(r => r.ticks * TICK).sort((a, b) => a - b)
    const calm = ran.filter(r => r.sort === "strong" && r.end === "won").map(r => r.quiet).sort((a, b) => a - b)
    // Walls and slopes slow players down much of the time, and now and then someone pushes them.
    const pace = (all: number[]): number | undefined => [...all].sort((a, b) => a - b)[Math.floor(all.length * 0.9)]
    const { walk, run, sneak } = this.speeds
    const never = this.never(w)
    return {
      ok: !findings.length, place: this.place, runs: ran.length, won: won.length, lost: lost.length,
      ...(this.ways.length ? { way: this.ways.map(x => x.name).join(", "), ...(times.length ? { seconds_to_goal: Math.round(times[times.length >> 1]!) } : {}) } : {}),
      ...(losses.length ? { losses } : {}),
      ...(findings.length ? { findings: findings.slice(0, MOST) } : {}), ...(note ? { note } : {}), ...(findings.length > MOST ? { more_findings: findings.length - MOST } : {}),
      ...(Object.keys(never).length ? { never, never_means: `what none of the ${ran.length} players came to. ${ran.filter(r => r.sort === "explores").length} of them explored for ${this.seconds} s, and the others went the known way. seconds= gives them longer` } : {}),
      feel: feel({ walk: pace(walk), run: pace(run), sneak: pace(sneak), ...(calm.length ? { quiet: calm[calm.length >> 1]! } : {}), ...(strongLose === undefined ? {} : { strong_lose: strongLose }), ...(weakLose === undefined ? {} : { weak_lose: weakLose }) }),
    }
  }

  /** Areas, things and rules of the place that no run came to. */
  private never(w: World): { areas?: Record<string, string>; unused?: string[]; rules?: string[] } {
    const { files, def } = this
    const areas = Object.fromEntries(Object.keys(def.areas ?? {}).filter(a => !this.went.has(a)).map(a => {
      const at = w.map.before(a, w.s.player.at)
      if (at && host.way(w.s.player.at, at)) return [a, "there is a way to it"]
      const shut = at && host.open(at[0], at[2]) !== null ? w.blockers(w.s.player.at, at) : []
      return [a, shut.length ? `at the start ${shut.map(n => `${n} ${JSON.stringify(w.thing(n)?.state ?? {})}`).join(" and ")} ${shut.length > 1 ? "are" : "is"} in the way` : "there is no way to it at the start"]
    }))
    const things = Object.entries(def.things).filter(([name, put]) => {
      const kind = files.kinds.get(put.put) ?? files.characters.get(put.put)
      return (kind?.on?.["use"] !== undefined || (kind && "carry" in kind && kind.carry)) && !this.used.has(name)
    }).map(([name]) => name)
    const rules: string[] = []
    for (const kind of new Set(Object.values(def.things).map(t => t.put))) {
      const k = files.kinds.get(kind) ?? files.characters.get(kind)
      const idle = Object.entries(def.things).every(([name, t]) => t.put !== kind || things.includes(name))
      for (const r of [...Object.keys(k?.on ?? {}), ...Object.keys(k?.events ?? {})]) if (!this.rules.has(`${kind}.${r}`) && !(idle && (r === "use" || r === "taken"))) rules.push(`${kind}.${r}`)
    }
    for (const r of Object.keys(def.on ?? {})) if (!this.rules.has(`${this.place}.${r}`)) rules.push(`${this.place}.${r}`)
    return { ...(Object.keys(areas).length ? { areas } : {}), ...(things.length ? { unused: things } : {}), ...(rules.length ? { rules } : {}) }
  }
}

/** What someone does who takes these steps. */
const through = (place: string, steps: Player["steps"]): TestDef => ({ place, play: ({ bot }) => { for (const s of steps) s(bot) } })

/** The state of all things and of the game, for a comparison. */
function state(w: World): Record<string, string> {
  const out: Record<string, string> = {}
  for (const t of w.s.things) { out[t.name] = t.gone ? "gone" : t.holder ? `with ${t.holder}` : "there"; for (const k in t.state) out[`${t.name}.${k}`] = JSON.stringify(t.state[k]) }
  for (const k in w.s.shared) out[`state.${k}`] = JSON.stringify(w.s.shared[k])
  return out
}

/** Why the player can't have a thing or use it, or nothing when they can. */
function away(p: Player, name: string): string | null {
  const { w } = p
  const t = w.thing(name)
  if (!t || t.holder === "player") return null
  if (t.gone) return `${name} is gone`
  if (t.holder) return `${t.holder} has ${name}`
  const first = p.begun.get(name)!
  // What was hidden at first shows when a rule says so.
  if (!t.shown) return first.shown ? `${name} is not shown` : null
  if (t.at[1] < p.lowest) return `${name} fell out of the world`
  // What was not moved is reached again when the way to it is open.
  if (distance(t.at, first.at) < 0.3) return null
  const middle = add(t.at, turned(t.turn, [0, w.map.sizeOf(t.model)[1] / 2, 0]))
  const reach = w.hands.reach, high = w.built(w.s.player).eyes
  for (const far of [0.5, 1, 1.4, 1.8]) for (let k = 0; k < 12; k++) {
    const x = middle[0] + Math.sin((k * Math.PI) / 6) * far * (reach / 2)
    const z = middle[2] - Math.cos((k * Math.PI) / 6) * far * (reach / 2)
    const y = host.open(x, z)
    if (y === null) continue
    const eyes: V3 = [x, y + high, z]
    if (distance(eyes, middle) > reach + 0.3) continue
    const hit = host.ray(eyes, middle, w.number(t))
    if (hit && (1 - hit.share) * distance(eyes, middle) > 0.4) continue
    if (host.way(w.s.player.at, [x, y, z])) return null
  }
  const area = w.map.areaOf(t.at)
  return `${name} lies where the player can't reach it${area ? `, in ${area}` : ""}`
}

/** The longest time in seconds in which nothing happened. What changes all the time is a clock and does not count. */
function quiet(p: Player): number {
  const looks = p.ticks / 30
  const all = [0, p.ticks]
  for (const ticks of p.changes.values()) if (ticks.length < Math.max(looks / 3, 4)) all.push(...ticks)
  all.sort((a, b) => a - b)
  return Math.max(...all.map((t, i) => (i ? t - all[i - 1]! : 0))) * TICK
}
