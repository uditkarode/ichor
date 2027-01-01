/** Plays a game through the controls of a player, for tests. */
import type { Files, TestDef } from "./defs.js"
import { hasPointer, isBodiless, shownAt } from "./camera.js"
import { choices, choose } from "./dialogue.js"
import { breathe, host } from "./host.js"
import type { V3 } from "./host.js"
import { nearest, Refusal } from "./refusal.js"
import { BUTTONS, isButton } from "./buttons.js"
import { takePad } from "./pads.js"
import type { PadInput } from "./pads.js"
import { keyboardKeys, ownKeys, settings } from "./settings.js"
import { add, clamp, distance, flat, headingTo, sub, turned, wrapped } from "./vec.js"
import { inWords, REST } from "./world.js"
import { endsOf, isStraight, onward, wayTo } from "./climbing.js"
import type { Via } from "./climbing.js"
import { routeOf, steer, vehicleOf } from "./vehicles.js"
import type { Input, World } from "./world.js"
import type { Screens } from "./screens.js"

/** What a test found wrong. It is thrown out of the test's own code, so that its line is known. */
export class Failed extends Error {
  readonly why: string
  /** `blocked` names the things that are in the way. */
  readonly more: { valid?: string[]; example?: string; from?: unknown; blocked?: string[] }
  constructor(why: string, more: { valid?: string[]; example?: string; from?: unknown; blocked?: string[] } = {}) { super(why); this.why = why; this.more = more }
}

export const TICK = 1 / 60
/** How far a trigger goes down before it counts as pressed, as in pkg/gpu/pad.blood. */
const PRESSED = 0.35
const LONGEST_WAY = 180
/** Seconds that the computer works on a test when it has no `timeout`. */
const TIMEOUT = 20
/** Seconds that a test can go on for while the time of its world stands still. */
const STANDS_STILL = 120
/** Ticks of a cutscene that is skipped, for each tick that someone waits for its end. */
const SKIPS = 240

/**
 * One tick of a game with its screens. While one of them pauses it, or after its end, only keys and buttons count. Tells whether
 * the place began anew.
 */
export function moment(w: World, screens: Screens, i: Input): boolean {
  screens.pass(i.dt)
  takePad(w, screens, i)
  if (i.escape) screens.escape(w)
  const plays = !w.s.screens.paused && w.s.stage === "play"
  if (plays) w.look(i)
  if (w.s.screens.menu === null) w.keys(w.s.cutscene || w.s.talk ? [] : i.keys, i.down)
  if (i.button !== undefined) screens.click(w, i.button)
  if (i.set) screens.set(w, ...i.set)
  if (i.drag) screens.drag(w, ...i.drag)
  if (plays && !w.s.screens.paused && w.s.stage === "play" && !w.s.next) w.step(i)
  // What a button of a screen that stops the world did can reach the goal too.
  else if (!w.s.next) w.judge()
  for (let k = 0; k < SKIPS && !w.s.screens.paused && w.s.cutscene?.skipping && w.s.stage === "play" && !w.s.next; k++) { if (k % 60 === 0) breathe(); w.step({ ...REST, yaw: w.s.player.heading, by_yaw: true }) }
  const again = w.keep() || w.restarts()
  const { word, quit } = w.wants
  if (word !== null) { screens.note(word); w.wants.word = null }
  if (quit) { host.quit(); w.wants.quit = false }
  // Custom settings screens opt in with settingsMenu.begin(). Always close an existing transaction on exit.
  if (w.s.screens.menu !== "settings" || !w.files.screens.has("settings")) settings().follow(w.s.screens.menu === "settings")
  settings().tell()
  screens.update(w)
  return again
}

/** Random numbers from 0 to 1 that are the same for the same seed, beside those of the world. */
export function dice(seed: number): () => number {
  let s = seed | 0
  return () => {
    let a = (s = (s + 0x6d2b79f5) | 0)
    a = Math.imul(a ^ (a >>> 15), a | 1)
    a ^= a + Math.imul(a ^ (a >>> 7), a | 61)
    return ((a ^ (a >>> 14)) >>> 0) / 4294967296
  }
}

/** Gets each tick of the bots while a test plays again with a picture. */
type Watcher = (w: World, screens: Screens, i: Input) => void
let watcher: Watcher | null = null
/** Lets `f` play while someone watches. */
export function watched(by: Watcher, f: () => void): void {
  watcher = by
  try { f() } finally { watcher = null }
}

export class Bot {
  readonly w: World
  private readonly def: TestDef
  protected readonly files: Files
  protected yaw: number
  protected pitch = 0
  private low = false
  /** The game's own keys that the bot keeps down. */
  private held: string[] = []
  /** Buttons of the gamepad that the bot keeps down. */
  private buttons: string[] = []
  /** Radians a second that the hand on the mouse turns the view. */
  protected turn = 5
  /** The bot's own random numbers. Those of the world would differ when its inputs are played again without it. */
  protected chance: () => number
  /** What the bot does now, for the answer when it goes wrong. */
  private doing = "start"
  get step(): string { return this.doing }
  set step(text: string) {
    if (text !== this.doing) this.w.story.add(this.w.s.time, `bot: ${text}`)
    this.doing = text
  }
  private count = 0
  /** Seconds that the processor had worked when the test began, and after the last tick. */
  private readonly from = breathe()
  private worked = this.from
  /** Whether cutscenes run to their end, and where the pointer is in the picture. */
  private watches = false
  private aim: readonly [number, number] | null = null
  get ticks(): number { return this.count }
  /** Seconds of the game that went by in this test, however often the place began anew, how often that was, and the ticks since time went on. */
  private spent = 0
  private anew = 0
  private still = 0
  /** The heading of the player after the last tick. */
  private faced: number
  protected readonly screens: Screens
  /** What is wrong with the screens that showed. */
  readonly ugly: { why: string; at: string; example: string }[] = []

  /** Keeps what is wrong with the screens that show now. */
  private judge(): void { for (const p of this.screens.check(this.w)) if (!this.ugly.some(x => x.why === p.why)) this.ugly.push(p) }

  constructor(w: World, files: Files, def: TestDef, screens: Screens) {
    this.w = w
    this.files = files
    this.def = def
    this.yaw = this.faced = w.s.player.heading
    this.screens = screens
    this.chance = dice(w.s.dice)
  }

  /** Looks where a rule or the test turned the player to. */
  private adopt(): void { this.yaw = this.w.s.player.heading; this.pitch = this.w.s.player.pitch }

  /** What the hands do in one tick, with the view as it is. */
  protected act(more: Partial<Input>): Input {
    const { player } = this.w.s
    if (player.heading !== this.faced) this.adopt()
    const i: Input = { ...REST, dt: TICK, yaw: this.yaw, pitch: this.pitch, sneak: this.low, by_yaw: true, ...(this.aim ? { pointer: this.aim } : {}), ...more, down: [...this.held, ...more.down ?? []], ...(more.pad || this.buttons.length ? { pad: { ...more.pad, down: [...this.buttons, ...more.pad?.down ?? []] } } : {}) }
    // A player who has seen it all skips what they can.
    if (this.w.s.cutscene ? !this.watches : this.w.s.talk && !this.w.s.talk.chooses) i.skip = true
    this.worked = breathe()
    this.count++
    const { time } = this.w.s
    const again = moment(this.w, this.screens, i)
    const went = again ? TICK : this.w.s.time - time
    this.spent += went
    this.still = went > 0 ? 0 : this.still + 1
    if (again) this.anew++
    if (again || i.looked || this.w.turned(i)) this.adopt()
    this.faced = this.w.s.player.heading
    if (this.aim && i.pointer) this.aim = i.pointer
    watcher?.(this.w, this.screens, i)
    return i
  }
  /** Fails with the first mistake that a rule or a screen made. */
  private heed(): void { const bad = this.w.problems[0]; if (bad) throw new Failed(`the rule ${bad.rule} failed`, { from: bad.error }) }
  /** Lets one tick pass. */
  tick(more: Partial<Input> = {}): void {
    if (this.w.leaves()) return
    this.act(more)
    this.judge()
    this.heed()
    if (this.def.always && !this.def.always({ world: this.w.face, player: this.w.playerFace })) throw new Failed("`always` is not true any more")
    this.over()
    if (this.spent > (this.def.within ?? 600)) throw new Failed(`the test takes longer than ${this.def.within ?? 600} seconds in the game${this.anew ? `, in which the place began anew ${this.anew} times` : ""}`)
    if (this.still * TICK > STANDS_STILL) {
      const by = this.stoppers()
      throw new Failed(`the test goes on for ${STANDS_STILL} seconds while the time of the world stands still, because ${this.w.s.stage === "won" ? "the game is won" : by.length ? `the screen ${by.join(" and ")} stops it` : "a screen stops it"}`)
    }
    const most = this.def.timeout ?? TIMEOUT
    // Whoever watches takes most of the time.
    if (!watcher && this.worked - this.from > most) throw new Failed(`the test takes longer than its timeout of ${most} seconds`, { example: this.def.timeout === undefined ? "begin nearer to what it checks, as with player.put(\"office\") or world.thing(\"safe\").open = true, make two tests of it, or give it timeout: 60" : "begin nearer to what it checks, or make two tests of it" })
  }
  /** Whether there is nothing left to do, since the game is won or went on to another place. A lost game ends the test, unless it waits for that. */
  protected over(): boolean {
    if (this.w.leaves()) return true
    if (this.w.s.stage === "lost") throw new Failed(`the game is lost${this.w.s.ending ? `: ${this.w.s.ending}` : ""}`)
    return this.w.s.stage === "won"
  }

  protected turnTo(yaw: number, pitch: number): boolean {
    const a = wrapped(yaw - this.yaw)
    const b = pitch - this.pitch
    this.yaw = wrapped(this.yaw + clamp(a, -this.turn * TICK, this.turn * TICK))
    this.pitch += clamp(b, -this.turn * TICK, this.turn * TICK)
    return Math.abs(a) < 0.02 && Math.abs(b) < 0.02
  }
  private point(where: string | V3): V3 {
    try { return this.w.point(where) } catch (e) { throw e instanceof Refusal ? new Failed(e.why, { ...(e.more.valid ? { valid: [...e.more.valid] } : {}) }) : e }
  }

  goTo(where: string | V3, how: { run?: boolean; sneak?: boolean; near?: number } = {}): void {
    const name = inWords(where)
    this.step = `go to ${name}`
    const to = typeof where === "string" ? (how.near === undefined ? this.w.map.before(where, this.w.s.player.at) : null) ?? this.point(where) : where
    this.goNear(to, how.near ?? (typeof where === "string" && this.w.person(where) ? 1 : 0.3), name, how)
  }
  protected goNear(to: V3, near: number, name: string, how: { run?: boolean; sneak?: boolean; climbs?: boolean }): void {
    const w = this.w
    let p = w.s.player
    if (p.rides) this.leave()
    let way: V3[] | null = null
    let held = 0
    let planned = -1
    let { anew } = this
    const begun = this.spent
    const ladders = w.s.things.some(t => w.kindOf(t).climb)
    while (flat(w.s.player.at, to) > near || (ladders && Math.abs(w.s.player.at[1] - to[1]) > 1.2)) {
      if (this.over()) return
      this.free()
      if (w.s.screens.paused) this.goOn()
      // The player is at the start again when the place began anew.
      if (anew !== this.anew) { anew = this.anew; way = null }
      p = w.s.player
      if (p.climbs) { if (how.climbs) return; this.tick({ jump: true }); continue }
      if (!way || held > 0.7 || this.spent - planned > 4) {
        if (held > 0.7) { this.around(); if (anew !== this.anew) continue }
        held = 0
        planned = this.spent
        way = isBodiless(w) || w.s.camera.view.name === "side" ? [to] : wayTo(w, p.at, to)
        // A door may still be on its way.
        for (let k = 0; !way && k < 180 && w.turns(); k++) { this.tick(); way = wayTo(w, p.at, to) }
        const via = way || !ladders ? null : onward(w, p.at, to)
        if (via) { this.climbAlong(via); this.step = `go to ${name}`; continue }
        if (!way && ladders && isStraight(p.at, to)) way = [to]
        if (!way) throw this.noWay(to, name)
      }
      while (way.length > 1 && flat(p.at, way[0]!) < 0.25) way.shift()
      const next = way[0]!
      if (way.length === 1 && flat(p.at, next) < 0.12) return
      const from: V3 = [...p.at]
      this.turnTo(headingTo(p.at, next), 0)
      const off = Math.abs(wrapped(headingTo(p.at, next) - this.yaw))
      const last = way.length === 1 && flat(p.at, next) < 0.8
      this.tick({ ahead: off < 1 ? (last ? 0.5 : 1) : 0, run: (how.run ?? false) && !last, sneak: this.low || (how.sneak ?? false) })
      held = off < 1 && flat(from, p.at) < 0.003 ? held + TICK : Math.max(held - TICK, 0)
      if (this.spent - begun > LONGEST_WAY) throw new Failed(`the player does not get to ${name} in ${LONGEST_WAY} seconds. They are ${flat(p.at, to).toFixed(1)} m away, in ${w.map.areaOf(p.at) ?? "no area"}`)
    }
  }
  /** Goes to one end of something to climb, and climbs to the other one. */
  private climbAlong(via: Via): void {
    const w = this.w, p = w.s.player, t = w.thing(via.on)!
    if (flat(p.at, via.from) > 0.35) this.goNear(via.from, 0.25, via.on, { climbs: true })
    this.step = `climb ${via.on}`
    for (let k = 0; k < 240 && !p.climbs && !this.over(); k++) { const there = this.turnTo(headingTo(p.at, t.at), 0); this.tick(there ? { ahead: 0.6 } : {}) }
    this.tick()
    for (let k = 0; k < 3600 && p.climbs && !this.over(); k++) this.tick({ ahead: via.rises ? 1 : -1 })
    if (!this.over() && (p.climbs || flat(p.at, via.to) > 1.5)) throw new Failed(`the player can't climb ${via.on} ${via.rises ? "up" : "down"}`, { blocked: [via.on] })
  }
  /** Climbs something from the end that is nearer to the other one. */
  climb(name: string): void {
    this.step = `climb ${name}`
    const w = this.w, t = w.thing(name)
    if (!t) throw new Failed(`there is no thing "${name}"`, { valid: w.s.things.filter(x => w.kindOf(x).climb).map(x => x.name) })
    if (!w.kindOf(t).climb) throw new Failed(`nobody can climb ${name}`, { example: "climb: true" })
    const ends = endsOf(w, t)
    if (!ends?.high) throw new Failed(ends ? `there is no floor to get off ${name} at its upper end` : `there is no place to stand at the lower end of ${name}`)
    const rises = Math.abs(w.s.player.at[1] - ends.low[1]) < Math.abs(w.s.player.at[1] - ends.high[1])
    this.climbAlong({ on: name, rises, from: rises ? ends.low : ends.high, to: rises ? ends.high : ends.low })
  }
  /** Gets out of what the player rides in. */
  leave(): void {
    const { player } = this.w.s
    if (!player.rides) return
    this.step = `get out of ${player.rides.in}`
    for (let k = 0; k < 600 && player.rides && !this.over(); k++) this.tick({ use: k % 120 === 30 })
    if (player.rides && !this.over()) throw new Failed(`the player can't get out of ${player.rides.in}`)
  }
  /** Drives what the player rides in to a place, or through some places after each other. */
  drive(where: string | V3 | readonly (string | V3)[], how: { speed?: number; near?: number } = {}): void {
    const w = this.w, p = w.s.player
    const all = (Array.isArray(where) && typeof where[0] !== "number" ? where : [where]) as (string | V3)[]
    const name = all.map(x => inWords(x)).join(", ")
    this.step = `drive to ${name}`
    const car = vehicleOf(w, p)
    if (!car || p.rides!.seat !== 0) throw new Failed("the player drives nothing", { valid: w.s.things.filter(t => w.kindOf(t).drives).map(t => t.name), example: 'bot.use("car")' })
    const route = routeOf(all.map(x => [...this.point(x)] as V3), { near: 2.5, ...how }), begun = w.s.time
    for (;;) {
      if (this.over() || !p.rides) return
      if (w.s.screens.paused) this.goOn()
      const to = steer(w, car, route, TICK)
      if (to === "there") { this.tick(); return }
      if (to === "stuck") throw new Failed(`${car.name} does not get on at ${car.at.map(x => x.toFixed(1)).join(", ")}, on the way to ${name}`)
      this.tick({ ahead: to.gas, side: to.side })
      if (w.s.time - begun > LONGEST_WAY) throw new Failed(`${car.name} does not get to ${name} in ${LONGEST_WAY} seconds. It is ${flat(car.at, route.points.at(-1)!).toFixed(1)} m away`)
    }
  }
  /** The screens that stop the world now. */
  protected stoppers(): string[] {
    const e = { world: this.w.face, player: this.w.playerFace }
    return [...this.files.screens].filter(([, d]) => d.pauses && (!d.show || d.show(e))).map(([name]) => name)
  }
  /** Gives a screen that stops the world a moment to go. The time of the world stands still meanwhile, so no rule can end it. */
  private goOn(): void {
    for (let t = 0; t < 90 && this.w.s.screens.paused; t++) this.tick()
    if (!this.w.s.screens.paused) return
    const valid = this.screens.buttons()
    throw new Failed(`the player can't walk while the screen ${this.stoppers().join(" and ")} stops the world`, valid.length ? { valid, example: `bot.click(${JSON.stringify(valid[0])})` } : { example: "a button in it whose press changes what show looks at" })
  }
  /** Waits until a cutscene or the lines of a dialogue are over. */
  protected free(): void {
    for (let t = 0; t < 600 && (this.w.s.cutscene || (this.w.s.talk && !this.w.s.talk.chooses)); t++) this.tick()
    if (this.w.s.talk) { const valid = choices(this.w).map(c => c.text); throw new Failed(`the player can't do that while the dialogue ${this.w.s.talk.name} waits for a choice`, { valid, example: `bot.choose(${JSON.stringify(valid[0] ?? "")})` }) }
  }
  /** A step to the side, away from what holds the player up. */
  protected around(): void { const side = this.chance() < 0.5 ? -1 : 1; for (let i = 0; i < 25; i++) this.tick({ side, ahead: -0.3 }) }

  /** Why there is no way: the things that would open one if they were gone. */
  protected noWay(to: V3, name: string): Failed {
    const w = this.w
    const from = w.s.player.at
    const guilty = w.blockers(from, to)
    const here = w.map.areaOf(from) ?? "where the player is"
    const what = guilty.map(n => `${n} ${JSON.stringify(w.thing(n)!.state)}`).join(" and ")
    return new Failed(guilty.length ? `there is no way from ${here} to ${name}: ${what} ${guilty.length > 1 ? "are" : "is"} in the way` : `there is no way from ${here} to ${name}`,
      guilty.length ? { blocked: guilty, example: `bot.use("${guilty[0]}")` } : {})
  }

  /** The point that the bot looks at for something. */
  private pointAt(what: string | V3): V3 {
    const at = this.point(what)
    const x = typeof what === "string" ? what : this.w.nameOf(what), t = x ? this.w.thing(x) : null, p = x ? this.w.person(x) : null
    return t ? add(at, turned(t.turn, [0, this.w.map.sizeOf(t.model)[1] / 2, 0])) : p ? this.w.pointOn(p, 1.3) : at
  }
  /** Whether something that had a name is not there any more. */
  private isLost(what: string | V3): boolean {
    const x = typeof what === "string" ? what : this.w.nameOf(what)
    return x !== null && !this.w.map.at(x) && (this.w.thing(x)?.gone ?? !this.w.person(x))
  }
  /** Turns the view towards something for one tick. Tells whether it is there. */
  private aimAt(what: string | V3): boolean {
    const to = this.pointAt(what), eyes = this.w.shoulder ? host.camera(this.yaw, this.pitch, this.w.shoulder) : this.w.eyes(this.w.s.player), way = sub(to, eyes)
    return this.turnTo(headingTo(eyes, to), Math.atan2(way[1], Math.hypot(way[0], way[2])))
  }
  lookAt(what: string | V3): void {
    this.step = `look at ${inWords(what)}`
    const to = (): V3 => this.pointAt(what)
    for (let i = 0; i < 180; i++) {
      const eyes = this.w.eyes(this.w.s.player)
      const way = sub(to(), eyes)
      if (this.turnTo(headingTo(eyes, to()), Math.atan2(way[1], Math.hypot(way[0], way[2])))) { this.tick(); return }
      this.tick()
    }
  }
  use(name: string): void {
    this.step = `use ${name}`
    const w = this.w
    let t = w.thing(name)
    let x = t ?? w.person(name)
    if (!x) throw new Failed(`there is no thing "${name}"`, { valid: nearest(name, [...w.s.things, ...w.s.people].map(o => o.name)) })
    if (t?.holder) throw new Failed(`${t.holder === "player" ? "the player" : t.holder} has ${name} already`)
    if (t && (t.gone || !t.shown)) throw new Failed(`${name} is not there`)
    this.free()
    const reach = w.hands.reach
    for (let i = 0; i < 6; i++) {
      if (flat(w.s.player.at, x.at) > reach * 0.75) this.goNear(t ? w.map.before(name, w.s.player.at) ?? x.at : x.at, t ? 0.25 : 1.2, name, {})
      if (this.over()) return
      // The place may have begun anew on the way.
      t = w.thing(name)
      x = t ?? w.person(name)
      if (!x) throw new Failed(`${name} is not there any more`)
      this.step = `use ${name}`
      this.lookAt(name)
      for (let k = 0; k < 4 && w.s.player.target !== name; k++) this.tick()
      if (w.s.player.target === name) { this.tick({ use: true }); this.tick(); return }
      // Someone who walks goes on meanwhile.
      if (t) break
    }
    const sees = w.s.player.target
    const def = t ? w.kindOf(t) : w.characterOf(w.person(name)!)
    if (!def.on?.["use"] && !("carry" in def && def.carry) && !("drives" in def && def.drives) && !("climb" in def && def.climb)) {
      const plain = this.files.plain.has(x.kind)
      throw new Failed(`${name} can't be used: ${plain ? `there is no kinds/${x.kind}.ts, so it only stands there` : `its kind ${x.kind} has no \`use\` rule and no \`carry\``}`, { example: plain ? `kinds/${x.kind}.ts: export default kind({ model: "${x.kind}", carry: true })` : "on: { use({ self, by }) { } }" })
    }
    if (w.hint(x) === null) throw new Failed(`${name} can't be used now: the hint of its kind ${x.kind} gives null`)
    const eyes = w.eyes(w.s.player)
    const middle = w.middle(name)
    const hit = host.ray(eyes, middle, t ? w.number(t) : -1)
    const before = hit && hit.share < 0.98 ? (hit.thing >= 0 ? w.slots[hit.thing]?.name ?? "something" : "a wall or something else of the scene") : sees
    const far = distance(eyes, middle)
    throw new Failed(`the player can't reach ${name}: ${before ? `${before} is in front of it` : far > reach ? `it is ${far.toFixed(1)} m from their eyes, and they reach ${reach} m` : `they look at it from ${far.toFixed(1)} m, and it is not what they aim at`}`, before && w.thing(before) ? { blocked: [before] } : {})
  }
  take(name: string): void {
    this.use(name)
    this.step = `take ${name}`
    if (!this.over() && !this.w.s.player.items.includes(name)) throw new Failed(`the player does not have ${name} after using it`, { example: "carry: true" })
  }
  throwAt(what: string | V3): void {
    this.step = `throw at ${inWords(what)}`
    const w = this.w
    if (!w.s.player.items.some(n => w.kindOf(w.thing(n)!).body === "loose")) throw new Failed("the player has nothing to throw", { valid: w.s.things.filter(t => w.kindOf(t).carry && w.kindOf(t).body === "loose").map(t => t.name), example: 'body: "loose", carry: true' })
    const at = this.point(what)
    // High enough to come down there: the flatter one of the two arcs.
    const eyes = w.eyes(w.s.player)
    const d = flat(eyes, at)
    const v = w.hands.throws
    const drop = at[1] - eyes[1]
    let best = 0
    let least = Infinity
    for (let a = -1; a < 1.2; a += 0.01) {
      const time = d / (v * Math.cos(a))
      const miss = Math.abs((v * Math.sin(a) + 1.2) * time - 4.905 * time * time - drop)
      if (miss < least - 1e-6) { least = miss; best = a }
    }
    for (let i = 0; i < 180; i++) { const there = this.turnTo(headingTo(eyes, at), best); this.tick(); if (there) break }
    const has = w.s.player.items.length
    this.tick({ throw: true })
    // Until it has left the hand.
    for (let i = 0; i < 40 && w.s.player.items.length === has && !this.over(); i++) this.tick()
  }
  press(key: string, seconds = 0.1, how: { at?: string | V3; pull?: number } = {}): void {
    this.step = `press ${key}`
    if (key === "escape") { this.tick({ escape: true, keyboard: true }); return }
    const { at, pull = 1 } = how
    if (pull !== 1 && !key.endsWith("_trigger")) throw new Failed(`${key} is down or not. Only a trigger goes down in part`, { valid: ["left_trigger", "right_trigger"], example: 'bot.press("right_trigger", 1, { pull: 0.5 })' })
    if (at !== undefined) for (let i = 0; i < 120 && !this.over(); i++) { const there = this.aimAt(at); this.tick(); if (there) break }
    if (isButton(key)) {
      // As far down as it counts as pressed.
      const down = pull < PRESSED ? [] : [key], pulls: PadInput["pulls"] = key === "left_trigger" ? [pull, 0] : key === "right_trigger" ? [0, pull] : [0, 0]
      for (let left = seconds, first = true; left > 0; left -= TICK, first = false) { if (at !== undefined && !this.isLost(at)) this.aimAt(at); this.tick({ pad: { pressed: first ? down : [], down, pulls } }) }
      return
    }
    const named = this.named(key)
    const hold = { w: { ahead: 1 }, s: { ahead: -1 }, a: { side: -1 }, d: { side: 1 }, shift: { run: true }, ctrl: { sneak: true }, space: { brake: true } }[key] ?? {}
    const once = key === "space" ? { jump: true } : key === "e" || (key === "click" && !named.length) ? { use: true } : key === "q" ? { throw: true } : {}
    const down = named
    if (at !== undefined && !this.isLost(at)) this.aimAt(at)
    this.tick({ ...hold, ...once, keys: named, down, keyboard: true })
    for (let left = seconds - TICK; left > 0; left -= TICK) { if (at !== undefined && !this.isLost(at)) this.aimAt(at); this.tick({ ...hold, down }) }
  }
  hold(key: string, on = true): void {
    this.step = `${on ? "hold" : "let go of"} ${key}`
    if (isButton(key)) {
      const pressed = on && !this.buttons.includes(key) ? [key] : []
      this.buttons = [...this.buttons.filter(b => b !== key), ...(on ? [key] : [])]
      this.tick({ pad: { pressed } })
      return
    }
    const named = this.named(key)
    if (!named.length) throw new Failed(`the game has no use for the key ${key}`, { valid: [...Object.values(keyboardKeys(this.files)).flat(), ...BUTTONS], example: `keys: { fire: "${key}" } in game.ts` })
    const fresh = named.filter(n => !this.held.includes(n))
    this.held = on ? [...this.held, ...fresh] : this.held.filter(n => !named.includes(n))
    this.tick(on ? { keys: fresh, keyboard: true } : {})
  }
  /** The names that the game has for a key. */
  private named(key: string): string[] { return Object.entries(ownKeys(this.files)).filter(([, all]) => all.includes(key)).map(([n]) => n) }
  /** Holds a stick of the gamepad to one side. */
  stick(which: "left" | "right", to: readonly [number, number], seconds = 0.5): void {
    this.step = `hold the ${which} stick at ${to.join(", ")}`
    for (let left = seconds; left > 0; left -= TICK) this.tick({ pad: { [which]: to } })
  }
  click(button: string): void {
    this.step = `click ${button}`
    this.onScreen({ button })
  }
  /** Gives a control on the screen another value. */
  set(name: string, value: number | boolean | string): void {
    this.step = `set ${name} to ${JSON.stringify(value)}`
    this.onScreen({ set: [name, value] })
  }
  /** Drags what is in a slot to another one. */
  drag(from: string, to: string): void {
    this.step = `drag ${from} to ${to}`
    this.onScreen({ drag: [from, to] })
  }
  private onScreen(what: Partial<Input>): void {
    this.screens.update(this.w)
    this.judge()
    try { this.tick(what) } catch (e) { throw e instanceof Refusal ? new Failed(e.why, { ...(e.more.valid ? { valid: [...e.more.valid] } : {}) }) : e }
  }
  /** Chooses what the player says in a dialogue. */
  choose(text: string): void {
    this.step = `choose ${text}`
    for (let t = 0; t < (this.w.s.talk || this.w.s.cutscene ? 1800 : 300) && !this.w.s.talk?.chooses && !this.over(); t++) this.tick()
    const all = choices(this.w).map(c => c.text)
    const n = all.indexOf(text)
    if (n < 0) throw new Failed(this.w.s.talk ? `there is no choice "${text}" now` : "nobody talks to the player", all.length ? { valid: all } : { example: 'world.talk("NAME")' })
    if (!this.reads(text)) throw new Failed(`no screen shows the choice "${text}"`, { example: "world.dialogue.choices.map(c => <button press={c.choose}><text>{c.text}</text></button>)" })
    choose(this.w, n)
    this.tick()
  }
  /** Lets a cutscene run to its end, as someone who does not skip it. */
  watch(): void {
    this.step = "watch the cutscene"
    if (!this.w.s.cutscene) throw new Failed("there is no cutscene to watch now", { valid: [...this.files.cutscenes.keys()], example: 'world.play("NAME")' })
    this.watches = true
    try { while (this.w.s.cutscene && !this.over()) this.tick() } finally { this.watches = false }
  }
  /** Points at something with the mouse and clicks it. */
  clickOn(what: string | V3): void {
    this.step = `click on ${inWords(what)}`
    this.free()
    const w = this.w
    if (!hasPointer(w)) throw new Failed("the mouse does not point at the world in this view", { example: 'player: { view: "above", pointer: true }' })
    const x = typeof what === "string" ? w.thing(what) ?? w.person(what) : null
    const at = (): readonly [number, number] => {
      const to = x ? w.middle(what) : this.point(what)
      const p = shownAt(w, !x || "home" in x ? to : w.pointOn(x, 1.1))
      if (p) return p
      if (!isBodiless(w)) throw new Failed(`${inWords(what)} is out of the picture, so the player can't click on it`, { example: `bot.goTo(${JSON.stringify(what)}, { near: 3 })` })
      // The camera goes there first.
      this.goNear(to, 0.5, inWords(what), {})
      return shownAt(w, to) ?? [w.size[0] / 2, w.size[1] / 2]
    }
    this.aim = at()
    this.tick()
    this.aim = at()
    this.tick({ click: true, pointer: this.aim })
    const got = w.s.pointer?.over
    if (x && got !== x.name && !w.s.next) throw new Failed(`${got ?? "something of the scene"} is in front of ${x.name} in the picture, so the click does not meet it`)
  }
  /** Turns the wheel of the mouse: below 0 the camera comes nearer. */
  turnWheel(by: number): void { this.tick({ wheel: by }) }
  /** Goes on until the player stands after a click, and a cutscene is over. */
  arrive(): void { this.step = "wait for the player to get there"; for (let t = 0; t < 7200 && (this.w.s.going || this.w.s.cutscene) && !this.over(); t++) this.tick(); this.wait(0.2) }
  reads(text: string): boolean { const all = this.screens.text(this.w); this.heed(); return all.includes(text) }
  happened(): string[] { return this.w.story.told(400) }
  sneak(on: boolean): void { this.low = on }
  wait(seconds: number): void { this.step = `wait ${seconds} seconds`; for (let left = seconds; left > 0; left -= TICK) this.tick() }
  waitUntil(fact: (e: { world: unknown; player: unknown }) => boolean, why: string, within = 30): void {
    this.step = `wait until ${why}`
    const is = (): boolean => fact({ world: this.w.face, player: this.w.playerFace })
    for (let left = within; left > 0; left -= TICK) {
      if (is()) return
      try { this.tick() } catch (e) { if (this.w.s.stage === "lost" && is()) return; throw e }
    }
    throw new Failed(`it does not happen within ${within} seconds: ${why}`)
  }
}
