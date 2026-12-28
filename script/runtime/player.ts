/**
 * Someone who plays by themselves, through the controls of a player, for `ichor bots`. They explore, do odd things, and can
 * follow a test like someone who knows how the game goes. The same seed plays the same way each time.
 */
import { Bot, dice, Failed, TICK } from "./bot.js"
import type { Files, PlaceDef, TestDef } from "./defs.js"
import { choices, choose } from "./dialogue.js"
import { host } from "./host.js"
import type { V3 } from "./host.js"
import { Refusal } from "./refusal.js"
import type { Screens } from "./screens.js"
import { keyboardKeys } from "./settings.js"
import { clamp, flat, headingTo, wrapped } from "./vec.js"
import type { Input, PersonState, ThingState, World } from "./world.js"

/** What someone met that a game should not have. */
export interface Trouble {
  what: "error" | "stuck" | "fell" | "lost"
  why: string
  /** Troubles with the same word are the same one. */
  key: string
  /** The tick of the run, and where in the place that was. */
  tick: number
  at: V3
  /** What was thrown, for `error`. */
  error?: unknown
}

/** Something that ends what the player does now, or all of it. */
class Enough extends Error {}
class Over extends Error {}
class Held extends Error {}

const SECOND = Math.round(1 / TICK)
/** Seconds that one deed of someone who explores may take, and one step of a test. */
const DEED = 15
const STEP = 40
const WALK = 120
/** Meters that count as getting on, seconds without that until someone tries to get free, and meters that count as free. */
const AWAY = 0.6
const HELD = 2.5
const FREE = 1.5
/** Meters below the lowest floor where nobody stands any more. */
const BELOW = 2
/** Heights of the open ground of a place, along lines that are a thirty-second of its size apart. */
const depths = ({ land }: PlaceDef): number[] => {
  if (!land) return []
  const steps = Array.from({ length: 33 }, (_, i) => (i / 32 - 0.5) * land.size)
  return steps.flatMap(x => steps.map(z => host.landAt(x, z).y))
}
/** Seconds between two looks at whether there is still a way back. */
const LOOKS_BACK = 2
/** Ticks between two looks at what changed. */
const PULSE = 30
/** Ticks over which a speed is measured. */
const STRIDE = 12
/** Presses on a screen that stops the world, until it counts as one that nobody gets out of. */
const PRESSES = 60
/** What someone says in a dialogue until they give up on it. */
const SAYS = 40
/** Seconds until they say something in a dialogue that waits for them. */
const ANSWERS = 4

/** How well someone plays. The numbers are guesses at a player who is new to such games and at one who isn't. */
export interface Skill {
  /** Radians a second that the hand on the mouse turns the view. */
  turn: number
  /** The longest pause before each step, in seconds. */
  waits: number
  /** How often in a second the hand slips for a moment. */
  slips: number
  /** Radians that a throw misses by at most. */
  aim: number
}
export const SKILLS = {
  strong: { turn: 7, waits: 0, slips: 0, aim: 0 },
  weak: { turn: 2.5, waits: 2, slips: 0.08, aim: 0.3 },
} as const satisfies Record<string, Skill>

/** What changed, and when: names of parts of the state with the ticks. */
type Changes = Map<string, number[]>

export class Player extends Bot {
  readonly troubles: Trouble[] = []
  readonly went = new Set<string>()
  readonly used = new Set<string>()
  readonly changes: Changes = new Map()
  /** The fastest that they went over the ground in half a second of steady steps, in meters a second. */
  readonly speeds: Record<"walk" | "run" | "sneak", number[]> = { walk: [], run: [], sneak: [] }
  /** The steps of a test that did not work. */
  failed: { step: string; why: string; thing: string | null }[] = []
  /** What someone who explores did and what worked, for others to do again. */
  readonly steps: ((bot: Bot) => void)[] = []
  /** Where each thing that the goal needs came to rest, and when. */
  readonly rested = new Map<string, { tick: number; at: V3 }>()

  /** Where each thing was at first, and whether it showed. */
  readonly begun: ReadonlyMap<string, { at: V3; shown: boolean }>

  private readonly skill: Skill
  private readonly needs: readonly string[]
  private readonly place: PlaceDef
  /** Middles of the areas that can be walked to at the start, and the start. */
  private readonly known: { name: string; at: V3 }[]
  /** The height below which nobody stands. */
  readonly lowest: number

  /** The ticks at which the deed of now and the whole run end. */
  private until = Infinity
  private last = Infinity
  /** What happens at a tick beside what the player is about: an odd deed in the middle of a test. */
  private later: { tick: number; what: () => void } | null = null
  /** How many steps are inside of each other. Only the outermost one is tried again. */
  private deep = 0
  /** Ticks that a dialogue waits for an answer. */
  private asked = 0
  private busy = false

  private ground: V3
  private anchor: V3
  private wanting = 0
  private paused = 0
  private falls = false
  /** Since when there is no way back to where they came from. */
  private shut: number | null = null
  private pace = { mode: "", from: [0, 0, 0] as V3, ticks: 0 }
  private pulses = new Map<string, string>()
  /** Whether they run where nothing says how to go. */
  private hurries = false
  /** What someone who explores leaves alone: the last thing on the way to the goal, which would end the game before they saw the rest. */
  private spares: string | null = null
  /** How often each deed was tried in each situation. */
  private readonly tried = new Map<string, Map<string, number>>()

  constructor(w: World, files: Files, screens: Screens, seed: number, skill: Skill, needs: readonly string[]) {
    super(w, files, { place: w.s.place, play() {} }, screens)
    this.chance = dice(seed * 7919 + 13)
    this.skill = skill
    this.turn = skill.turn
    this.needs = needs
    this.place = files.places.get(w.s.place)!
    const { at } = w.s.player
    this.begun = new Map(w.s.things.map(t => [t.name, { at: [...t.at] as V3, shown: t.shown }]))
    this.ground = [...at]
    this.anchor = [...at]
    const areas = [...new Set([...Object.keys(this.place.areas ?? {}), ...w.map.spots().filter(s => !s.includes("."))])]
    this.known = [{ name: "the start", at: [...at] }]
    for (const name of areas) { const p = w.map.at(name); if (p && host.way(at, p)) this.known.push({ name, at: p }) }
    this.lowest = Math.min(at[1], ...areas.map(a => w.map.at(a)?.[1] ?? 0), ...depths(this.place)) - BELOW
  }

  toss(): number { return this.chance() }
  /** Lets chance go another way from here on. */
  reseed(seed: number): void { this.chance = dice(seed) }

  // --- Time

  override tick(more: Partial<Input> = {}): void {
    const n = this.ticks
    if (n >= this.last) throw new Over()
    if (n >= this.until) throw new Enough()
    const i = this.act(more)
    this.notice(i)
    if (this.w.s.stage !== "play" || this.w.s.next) throw new Over()
    if (this.busy) return
    this.asked = this.w.s.talk?.chooses ? this.asked + 1 : 0
    if (this.asked > ANSWERS * SECOND) this.busily(() => this.free())
    const odd = this.later
    if (odd && n >= odd.tick) { this.later = null; odd.what() }
    if (this.paused > SECOND) this.busily(() => this.leaveScreen())
    if (this.skill.slips && this.chance() < this.skill.slips * TICK) this.busily(() => this.slip())
  }
  protected override act(more: Partial<Input>): Input {
    const { button } = more
    try { return super.act(more) } catch (error) {
      if (error instanceof Refusal && button !== undefined) throw error
      // A mistake outside of a rule leaves the world in the middle of a tick.
      this.trouble({ what: "error", why: "", key: String(error), error })
      throw new Over()
    }
  }
  protected override goNear(to: V3, near: number, name: string, how: { run?: boolean; sneak?: boolean }): void { super.goNear(to, near, name, this.hurries ? { run: true, ...how } : how) }
  /** Sees a cutscene to its end and says something in a dialogue, whatever that is. */
  protected override free(): void {
    for (let said = 0; said < SAYS; said++) {
      for (let t = 0; t < 10 * SECOND && (this.w.s.cutscene || (this.w.s.talk && !this.w.s.talk.chooses)); t++) this.tick()
      const all = choices(this.w)
      if (!all.length) return
      choose(this.w, Math.floor(this.chance() * all.length))
      this.tick()
    }
  }
  private busily(what: () => void): void { this.busy = true; try { what() } finally { this.busy = false } }

  /** Lets the player do something for some seconds at most. Returns why it did not work, if so. */
  private attempt(seconds: number, what: () => void): Failed | null {
    const before = this.until
    const deep = this.deep
    this.until = Math.min(before, this.ticks + Math.round(seconds * SECOND))
    try { what(); return null } catch (e) {
      this.deep = deep
      if (e instanceof Failed) return e
      if (e instanceof Refusal) return new Failed(e.why)
      if (e instanceof Held) { this.until = before; this.escape(); return new Failed("something holds the player up") }
      if (e instanceof Enough && this.ticks < before) return new Failed("it takes too long")
      throw e
    } finally { this.until = before }
  }

  /** Plays, and takes what ends the run. */
  play(ticks: number, what: () => void): void {
    this.last = this.ticks + ticks
    try { what() } catch (e) { if (!(e instanceof Over || e instanceof Enough || e instanceof Held)) throw e }
    this.last = this.until = Infinity
    this.deep = 0
    this.spares = null
    this.hurries = false
  }
  get isOver(): boolean { return this.w.s.stage !== "play" || this.w.s.next !== null || this.troubles.some(t => t.what === "stuck" || (t.what === "error" && !t.why)) }

  // --- What the player meets

  private trouble(t: Omit<Trouble, "tick" | "at"> & Partial<Pick<Trouble, "tick" | "at">>): void {
    if (this.troubles.some(x => x.key === t.key)) return
    this.troubles.push({ tick: this.ticks, at: [...this.w.s.player.at], ...t })
  }

  private notice(i: Input): void {
    const { w, ticks: n } = this
    const p = w.s.player
    if (w.problems.length) {
      for (const x of w.problems) this.trouble({ what: "error", why: `the rule ${x.rule} failed`, key: `${x.rule} ${String(x.error)}`, error: x.error })
      w.problems = []
    }
    // What is used in this tick may bring up a screen that stops the world from the next one on.
    if (!this.paused) {
      if (i.use && p.target) this.used.add(p.target)
      for (const name of p.items) this.used.add(name)
    }
    // Nobody goes anywhere in a cutscene or a dialogue.
    if (w.s.cutscene || w.s.talk) { this.anchor = [...p.at]; this.wanting = 0; return }
    this.paused = w.s.screens.paused ? this.paused + 1 : 0
    if (this.paused) return
    if (p.grounded) { this.ground = [...p.at]; this.falls = false }
    else if (!this.falls && p.at[1] < this.lowest) {
      this.falls = true
      this.trouble({ what: "fell", why: "the player falls out of the world", key: "fell", at: this.ground })
    }
    this.noteHeld(i, p.at)
    this.measure(i, p)
    if (n % 6 === 0) {
      const area = w.map.areaOf(p.at)
      if (area) this.went.add(area)
      for (const name of this.needs) this.rest(name)
    }
    if (n % PULSE === 0) this.pulse()
    if (n % (LOOKS_BACK * SECOND) === 0 && p.grounded) this.shut = this.isShut() ? this.shut ?? n : null
  }

  /** Watches for a player who wants to go and does not get on. */
  private noteHeld(i: Input, at: V3): void {
    if (flat(at, this.anchor) > AWAY || Math.abs(at[1] - this.anchor[1]) > AWAY) { this.anchor = [...at]; this.wanting = 0; return }
    if (Math.abs(i.ahead) + Math.abs(i.side) > 0.4) this.wanting++
    if (this.wanting > HELD * SECOND && !this.busy) { this.wanting = 0; throw new Held() }
  }
  private measure(i: Input, p: World["s"]["player"]): void {
    const mode = i.ahead === 1 && !i.side && p.grounded ? (p.runs ? "run" : p.sneaks ? "sneak" : "walk") : ""
    const { pace } = this
    // The first half second goes by until the speed is that of the new way to go.
    if (mode !== pace.mode || !mode) { this.pace = { mode, from: pace.from, ticks: -PULSE }; return }
    if (++pace.ticks === 0) pace.from = [...p.at]
    if (pace.ticks < STRIDE) return
    this.speeds[mode as "walk"].push(flat(pace.from, p.at) / (STRIDE * TICK))
    pace.ticks = -1
  }
  private rest(name: string): void {
    const x = this.w.thing(name)
    if (!x || x.holder) return
    const was = this.rested.get(name)
    if (!was || flat(was.at, x.at) > 0.02 || Math.abs(was.at[1] - x.at[1]) > 0.02) this.rested.set(name, { tick: this.ticks, at: [...x.at] })
  }

  /** Notes which parts of the state are other than half a second ago. */
  private pulse(): void {
    const { s } = this.w
    const look = (key: string, value: unknown): void => {
      const now = typeof value === "string" ? value : JSON.stringify(value) ?? ""
      const was = this.pulses.get(key)
      if (was === now) return
      this.pulses.set(key, now)
      if (was === undefined) return
      const all = this.changes.get(key)
      if (all) all.push(this.ticks)
      else this.changes.set(key, [this.ticks])
    }
    for (const t of s.things) { look(t.name, t.holder ?? (t.gone || !t.shown ? "gone" : "")); for (const k in t.state) look(`${t.name}.${k}`, t.state[k]) }
    for (const p of s.people) { look(`${p.name} says`, p.saying?.text ?? ""); look(`${p.name} sees`, "player" in p.sees); for (const k in p.state) look(`${p.name}.${k}`, p.state[k]) }
    for (const k in s.shared) look(`state.${k}`, s.shared[k])
    look("hint", s.player.hint && s.player.hint.until > s.time ? s.player.hint.text : "")
    look("areas", this.went.size)
  }

  // --- Getting free

  /** Tries all ways out of a spot, as a player would. */
  private escape(): void {
    const from: V3 = [...this.w.s.player.at]
    const begun = this.ticks
    const first = this.chance() * 2 * Math.PI
    let far = 0
    this.busily(() => {
      for (let k = 0; k < 12 && far < FREE; k++) {
        const to = wrapped(first + (k * 5 * Math.PI) / 6)
        for (let turning = true; turning;) { turning = !this.turnTo(to, 0); this.tick() }
        if (this.w.s.player.target && k % 4 === 3) this.tick({ use: true })
        const leg: V3 = [...this.w.s.player.at]
        for (let t = 0; t < 70 && far < FREE; t++) { this.tick({ ahead: 1, run: k % 2 === 1, sneak: false, jump: t === 20 }); far = Math.max(far, flat(this.w.s.player.at, from), flat(this.w.s.player.at, leg)) }
      }
    })
    this.anchor = [...this.w.s.player.at]
    this.wanting = 0
    if (far >= FREE) return
    const near = this.w.s.people.filter(p => flat(p.at, from) < FREE).map(p => p.name)
    this.trouble({ what: "stuck", why: `the player can't get away from here by walking and jumping${near.length ? `, with ${near.join(" and ")} beside them` : ""}`, key: `stuck ${Math.round(from[0] / 2)} ${Math.round(from[2] / 2)}`, tick: begun, at: from })
    throw new Over()
  }

  /** Whether the player is in a part of the place that no known area can be reached from any more. */
  private isShut(): boolean {
    const { at } = this.w.s.player
    const here = this.w.map.areaOf(at)
    const others = this.known.filter(k => k.name !== here && flat(k.at, at) > 3).sort((a, b) => flat(a.at, at) - flat(b.at, at))
    return others.length > 0 && !others.some(k => host.way(at, k.at))
  }
  /** At the end of a run: whether someone who is shut in can open a way with what is in reach. */
  checkShut(): void {
    if (this.shut === null || !this.isShut()) return
    const since = this.shut
    const { w } = this
    this.busy = true
    this.play(40 * SECOND, () => {
      for (let round = 0; round < 3; round++) {
        for (const x of this.usable()) {
          this.attempt(6, () => this.use(x.name))
          if (!this.isShut()) return
        }
      }
      const { at } = w.s.player
      const others = this.known.filter(k => flat(k.at, at) > 3).sort((a, b) => flat(a.at, at) - flat(b.at, at))
      const { blocked } = this.noWay(others[0]!.at, others[0]!.name).more
      const things = (blocked ?? []).map(n => `${n} ${JSON.stringify(w.thing(n)!.state)}`).join(" and ")
      const here = w.map.areaOf(at)
      this.trouble({ what: "stuck", why: `the player can't get out of ${here ?? "here"} any more${things ? `: ${things} is in the way, and using what is in reach does not open it` : ""}`, key: `shut ${here ?? ""} ${(blocked ?? []).join(" ")}`, tick: since })
    })
    this.busy = false
  }

  /** Presses what there is on a screen that stops the world, until it goes on. */
  private leaveScreen(): void {
    const { w } = this
    const begun = this.ticks
    const own = Object.keys(this.files.game.keys ?? {})
    const pressed = new Map<string, number>()
    for (let k = 0; k < PRESSES && w.s.screens.paused; k++) {
      const all = [...this.screens.buttons().map(b => `button ${b}`), ...own.map(o => `key ${o}`)]
      if (!all.length) break
      const least = Math.min(...all.map(x => pressed.get(x) ?? 0))
      const x = this.pick(all.filter(a => (pressed.get(a) ?? 0) === least))
      pressed.set(x, least + 1)
      this.tick(x.startsWith("key ") ? { keys: [x.slice(4)] } : { button: x.slice(7) })
      for (let t = 0; t < 8 && w.s.screens.paused; t++) this.tick()
    }
    if (!w.s.screens.paused) return
    const names = this.stoppers()
    this.trouble({ what: "stuck", why: `the screen ${names.join(" and ")} stops the world, and ${pressed.size ? "none of its buttons and no key ends that" : "it has no button that could end that"}`, key: `screen ${names.join(" ")}`, tick: begun })
    throw new Over()
  }

  // --- Someone who explores

  private pick<T>(list: readonly T[]): T { return list[Math.floor(this.chance() * list.length)]! }
  private between(low: number, high: number): number { return low + (high - low) * this.chance() }
  private usable(): (ThingState | PersonState)[] {
    const { w } = this
    return [
      ...w.s.things.filter(t => !t.gone && t.shown && !t.holder && t.name !== this.spares && (w.kindOf(t).carry || w.kindOf(t).on?.["use"]) && w.hint(t) !== null),
      ...w.s.people.filter(p => w.characterOf(p).on?.["use"] && w.hint(p) !== null),
    ]
  }

  /** Goes on for some seconds. `odd` is the part of the deeds that make no sense. */
  explore(seconds: number, odd: number): void {
    const end = this.ticks + seconds * SECOND
    this.spares = odd && this.chance() < 0.8 ? this.needs[this.needs.length - 1] ?? null : null
    this.deep++
    while (this.ticks < end) {
      const before = this.ticks
      this.hurries = this.chance() < 0.7
      this.attempt(Math.min(DEED, (end - before) / SECOND), () => { if (this.chance() < odd) this.fool(); else this.seek() })
      if (this.ticks === before) this.tick()
    }
    this.deep--
    this.spares = null
    this.hurries = false
  }
  /** An odd deed of some seconds in the middle of a test. */
  strays(tick: number, seconds: number, after: () => void): void {
    this.later = { tick, what: () => {
      // The step of the test that this comes in between has its time left after it.
      const { until, ticks } = this
      this.until = Infinity
      this.explore(seconds, 0.7)
      this.until = until + this.ticks - ticks
      after()
    } }
  }

  /** What there is to do now depends on the state of the things. Numbers that go up and down all the time say nothing. */
  private situation(): string {
    const { s } = this.w
    const out: string[] = []
    const add = (key: string, value: unknown): void => { if (typeof value !== "number" && (this.changes.get(key)?.length ?? 0) < 12) out.push(JSON.stringify(value) ?? "") }
    for (const t of s.things) { out.push(t.gone ? "x" : t.holder ? "h" : t.shown ? "." : "-"); for (const k in t.state) add(`${t.name}.${k}`, t.state[k]) }
    for (const k in s.shared) add(`state.${k}`, s.shared[k])
    return out.join()
  }
  /** Does what they did least often in such a situation. */
  private seek(): void {
    const { w } = this
    const now = this.situation()
    const tried = this.tried.get(now) ?? new Map<string, number>()
    this.tried.set(now, tried)
    const deeds: { name: string; to: V3; what: (bot: Bot) => void }[] = []
    for (const x of this.usable()) deeds.push({ name: `use ${x.name}`, to: w.map.before(x.name, w.s.player.at) ?? x.at, what: b => b.use(x.name) })
    for (const x of [...w.s.things, ...w.s.people]) {
      const on = (this.files.kinds.get(x.kind) ?? this.files.characters.get(x.kind))?.on
      if (on?.["touch"] && !("gone" in x && x.gone)) deeds.push({ name: `touch ${x.name}`, to: x.at, what: b => b.goTo(x.name, { near: 0.2, run: true }) })
    }
    for (const k of this.known) if (k.name !== w.map.areaOf(w.s.player.at)) { const run = this.chance() < 0.5; deeds.push({ name: `go to ${k.name}`, to: k.at, what: b => b.goTo(k.at, { run }) }) }
    for (const name of Object.keys(this.place.areas ?? {})) { const at = w.map.at(name); if (at && !this.known.some(k => k.name === name)) deeds.push({ name: `go to ${name}`, to: at, what: b => b.goTo(at) }) }
    if (this.isArmed()) { const to = this.pick([...this.known.map(k => k.at), ...w.s.things.filter(t => !t.gone && !t.holder).map(t => t.at)]); deeds.push({ name: "throw", to: w.s.player.at, what: b => b.throwAt(to) }) }
    for (const [name, [key]] of Object.entries(keyboardKeys(this.files))) if (key !== undefined) deeds.push({ name: `press ${name}`, to: w.s.player.at, what: b => b.press(key) })
    const order = deeds.map(d => ({ d, by: (tried.get(d.name) ?? 0) + (this.used.has(d.name.slice(4)) ? 0.5 : 0) + this.chance() })).sort((a, b) => a.by - b.by)
    for (const { d } of order.slice(0, 10)) {
      tried.set(d.name, (tried.get(d.name) ?? 0) + 1)
      if (d.to !== w.s.player.at && !host.way(w.s.player.at, d.to)) continue
      this.steps.push(d.what)
      try { d.what(this) } catch (e) { if (e instanceof Failed) this.steps.pop(); throw e }
      return
    }
    this.wander()
  }
  private isArmed(): boolean { return this.w.s.player.items.some(n => this.w.kindOf(this.w.thing(n)!).body === "loose") }

  /** Does something that makes no sense, as players do. */
  private fool(): void {
    const { w } = this
    const near = this.usable().filter(x => flat(x.at, w.s.player.at) < 4)
    const deeds: [number, () => void][] = [
      [3, () => this.wander()], [2, () => this.scramble()], [2, () => this.mash(this.between(1, 3))], [0.5, () => this.wait(this.between(0.5, 3))],
      [this.isArmed() ? 4 : 0, () => this.fling()], [near.length ? 3 : 0, () => { const x = this.pick(near); this.use(x.name); if (this.chance() < 0.5) this.use(x.name) }],
      [this.files.game.keys ? 1 : 0, () => this.press(this.pick(Object.values(keyboardKeys(this.files)).flat()))],
    ]
    let at = this.chance() * deeds.reduce((sum, d) => sum + d[0], 0)
    for (const [much, what] of deeds) if ((at -= much) < 0) return what()
  }
  /** Goes straight on, also into walls and corners and over edges. */
  private wander(): void {
    const how = { ahead: 1, run: this.chance() < 0.6, sneak: this.chance() < 0.1 }
    const jumps = this.chance() < 0.4
    this.face(this.chance() * 2 * Math.PI)
    for (let turns = this.pick([1, 2, 3]); turns > 0; turns--) {
      let still = 0
      for (let t = 0; t < 8 * SECOND && still < 25; t++) {
        const from = this.w.s.player.at
        this.tick({ ...how, jump: jumps && t % 40 === 20 })
        still = flat(from, this.w.s.player.at) < 0.005 ? still + 1 : 0
      }
      for (let t = 0; t < 30; t++) this.tick({ ahead: 1, side: turns % 2 ? 1 : -1, jump: t === 5 })
      this.face(this.yaw + this.between(1.5, 4.5))
    }
  }
  /** Runs at something and jumps, to get onto or over it. */
  private scramble(): void {
    const { w } = this
    const all = w.s.things.filter(t => !t.gone && t.shown && !t.holder && w.map.sizeOf(t.model)[1] < 1.4 && w.map.sizeOf(t.model)[0] > 0.2)
    if (!all.length) return this.wander()
    const x = this.pick(all)
    const size = w.map.sizeOf(x.model)
    const reach = Math.max(size[0], size[2]) / 2 + 0.7
    this.attempt(8, () => this.goNear(w.map.before(x.name, w.s.player.at) ?? x.at, reach, x.name, {}))
    const run = this.chance() < 0.7
    for (let k = 0; k < 2; k++) {
      this.face(headingTo(w.s.player.at, x.at) + (k ? this.between(-0.6, 0.6) : 0))
      for (let t = 0; t < 1.5 * SECOND; t++) this.tick({ ahead: 1, run, jump: flat(w.s.player.at, x.at) < reach + 0.3 })
    }
  }
  private mash(seconds: number): void {
    let more: Partial<Input> = {}
    for (let t = 0; t < seconds * SECOND; t++) {
      if (t % 12 === 0) more = { ahead: this.pick([1, 1, 1, 0, -1]), side: this.pick([-1, 0, 0, 1]), run: this.chance() < 0.4, sneak: this.chance() < 0.2 }
      this.yaw = wrapped(this.yaw + this.between(-0.12, 0.12))
      this.pitch = clamp(this.pitch + this.between(-0.05, 0.05), -1.2, 1.2)
      this.tick({ ...more, jump: this.chance() < 0.03, use: this.chance() < 0.04, throw: this.chance() < 0.01 })
    }
  }
  private fling(): void {
    this.face(this.chance() * 2 * Math.PI, this.between(-0.5, 0.8))
    this.tick({ throw: true })
    for (let t = 0; t < SECOND; t++) this.tick()
  }
  private face(yaw: number, pitch = 0): void { while (!this.turnTo(yaw, pitch)) this.tick() }
  /** The hand slips, as it does with someone who is new to this. */
  private slip(): void { const more = { ahead: this.pick([1, 0, -1]), side: this.pick([-1, 1]) }; for (let t = 0; t < 20; t++) this.tick(more) }

  // --- Someone who follows a test

  /** Goes through a test. What does not work is tried again after what is in the way was used, and then left out. */
  playThrough(def: TestDef): void {
    const { face, playerFace } = this.w
    this.failed = []
    try { def.play({ bot: this, world: face, player: playerFace, expect() {} }) } catch (e) { if (e instanceof Over || e instanceof Enough || e instanceof Held) throw e }
  }
  private step_(name: string, thing: string | null, tries: number, what: () => void, seconds = STEP): void {
    if (this.deep) return what()
    this.deep++
    try {
      if (this.skill.waits) this.wait(this.chance() * this.skill.waits)
      let failed: Failed | null = null
      for (let k = 0; k < tries; k++) {
        failed = this.attempt(seconds, what)
        if (!failed) return
        const { blocked } = failed.more
        if (blocked) for (const b of blocked.slice(0, 2)) this.attempt(DEED, () => this.use(b))
        else this.attempt(2, () => (k ? this.around() : this.wait(1)))
      }
      if (failed) this.failed.push({ step: name, why: failed.why, thing })
    } finally { this.deep-- }
  }
  private has(name: string): boolean { return this.w.s.player.items.includes(name) }
  override goTo(where: string | V3, how: { run?: boolean; sneak?: boolean; near?: number } = {}): void { this.step_(`go to ${typeof where === "string" ? where : "a point"}`, null, 3, () => super.goTo(where, how), WALK) }
  override lookAt(what: string | V3): void { this.step_("look", null, 1, () => super.lookAt(what)) }
  override use(name: string): void { if (!this.has(name)) this.step_(`use ${name}`, name, 3, () => super.use(name)) }
  override take(name: string): void { if (!this.has(name)) this.step_(`take ${name}`, name, 3, () => super.take(name)) }
  override throwAt(what: string | V3): void { this.step_("throw", null, 1, () => { super.throwAt(what) }) }
  override choose(text: string): void { this.step_(`choose ${text}`, null, 1, () => super.choose(text)) }
  override watch(): void { this.step_("watch", null, 1, () => super.watch(), WALK) }
  override clickOn(what: string | V3): void { this.step_(`click on ${typeof what === "string" ? what : "a point"}`, null, 3, () => super.clickOn(what)) }
  override arrive(): void { this.step_("arrive", null, 1, () => super.arrive(), WALK) }
  override press(key: string, seconds = 0.1): void { this.step_(`press ${key}`, null, 1, () => super.press(key, seconds), seconds + 5) }
  override click(button: string): void { this.step_(`click ${button}`, null, 1, () => super.click(button)) }
  override wait(seconds: number): void { this.step_("wait", null, 1, () => super.wait(seconds), seconds + 5) }
  override waitUntil(fact: (e: { world: unknown; player: unknown }) => boolean, why: string, within = 30): void { this.step_(`wait until ${why}`, null, 1, () => super.waitUntil(fact, why, within), within + 5) }

  /** What they do on the screen at the end. */
  epilogue(): void {
    if (this.w.s.next || this.troubles.some(t => t.what === "error" && !t.why)) return
    this.busy = true
    for (let t = 0; t < 20; t++) this.notice(this.act({}))
    const all = this.screens.buttons()
    if (all.length) { this.notice(this.act({ button: this.pick(all) })); for (let t = 0; t < 20; t++) this.notice(this.act({})) }
  }
}
