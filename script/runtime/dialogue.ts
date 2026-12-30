/** Dialogues: lines, and choices of the player that lead to other lines. The world goes on meanwhile, and the two who talk stand and look at each other. */
import { turnFrom } from "./camera.js"
import type { Pose } from "./camera.js"
import { facing, linesOf } from "./cutscene.js"
import type { Line } from "./cutscene.js"
import type { ChoiceDef, DialogueDef, StepDef } from "./defs.js"
import { halt, turn } from "./people.js"
import { Refusal, unknown } from "./refusal.js"
import { flat, headingTo } from "./vec.js"
import type { PersonState, ThingState, World } from "./world.js"

export interface TalkState {
  name: string
  /** Who the player talks to. */
  with: string
  step: string
  line: number
  begun: number
  /** Whether the last line was said, and the player has to choose. */
  chooses: boolean
}
/** Seconds before a key can end a line, so that the key that began it does not. */
const LEAST = 0.25
/** Meters from which on the two are filmed. */
const NEAR = 5

const defOf = (w: World, name: string): DialogueDef => { const d = w.files.dialogues.get(name); if (!d) throw unknown("dialogue", name, [...w.files.dialogues.keys()]); return d }
const stepOf = (w: World, t: TalkState): StepDef => defOf(w, t.name).steps[t.step]!
/** The lines of a step. A text alone is said by whom the player talks to. */
const said = (t: TalkState, d: StepDef): readonly Line[] => typeof d.says === "string" ? [[t.with, d.says]] : linesOf(d.says)

export function talk(w: World, name: string): void {
  const def = defOf(w, name)
  if (!w.s.people.some(p => p.name === def.with)) throw new Refusal(`${def.with} of the dialogue ${name} is no character of the place ${w.s.place}`, { valid: w.s.people.map(p => p.name) })
  const start = def.start ?? Object.keys(def.steps)[0]
  w.s.going = null
  w.s.talk = { name, with: def.with, step: "", line: 0, begun: w.s.time, chooses: false }
  w.story.add(w.s.time, `dialogue ${name}`, `the dialogue ${name} begins`)
  go(w, start)
}
/** Goes to a step, or ends the dialogue without one. */
function go(w: World, to: string | null | undefined): void {
  const t = w.s.talk
  // The rule that told the step can end the game.
  if (!t) return
  const def = defOf(w, t.name)
  if (to === null || to === undefined) return stop(w, def)
  if (!Object.hasOwn(def.steps, to)) throw unknown(`step of the dialogue ${t.name}`, to, Object.keys(def.steps))
  Object.assign(t, { step: to, line: 0, begun: w.s.time, chooses: false })
  const d = def.steps[to]!
  if (d.do) w.call(`${t.name}.do`, d.do, {})
  if (w.s.talk !== t) return
  if (!said(t, d).length) settle(w, t, d)
  else tell(w, t, d)
}
/** Whoever says a line: a character, the player or a thing, such as a radio. */
const speakerOf = (w: World, who: string): PersonState | ThingState | null => w.person(who) ?? w.thing(who)
function tell(w: World, t: TalkState, d: StepDef): void {
  const [who, text] = said(t, d)[t.line]!
  if (who !== null && !speakerOf(w, who)) throw unknown(`speaker in the step ${t.step} of the dialogue ${t.name}`, who, ["player", ...w.s.people.map(p => p.name), ...w.s.things.map(x => x.name)])
  w.story.add(w.s.time, `line ${text}`, `${who ?? "the narrator"} says "${text}"`)
  w.s.camera.jumps = true
}
/** After the last line of a step: the choices, or the next step. */
function settle(w: World, t: TalkState, d: StepDef): void {
  if (choices(w).length) { t.chooses = true; t.begun = w.s.time; return }
  if (d.choices?.length && d.next === undefined) throw new Refusal(`no choice of the step ${t.step} of the dialogue ${t.name} is open to the player now`, { example: 'a choice without `if`, or `next: "..."` for the step' })
  go(w, typeof d.next === "function" ? w.call(`${t.name}.next`, d.next, {}) as string | null | undefined : d.next)
}
function stop(w: World, def: DialogueDef): void {
  const { name } = w.s.talk!
  w.s.talk = null
  w.filming = null
  turnFrom(w, 0)
  w.story.add(w.s.time, `dialogue ${name}`, `the dialogue ${name} ends`)
  if (def.end) w.call(`${name}.end`, def.end, {})
}

/** What the player can say now. */
export function choices(w: World): ChoiceDef[] { const t = w.s.talk; return t ? (stepOf(w, t).choices ?? []).filter(c => !c.if || w.call(`${t.name}.if`, c.if, {}) === true) : [] }
/** Goes on to the next line. */
export function goOn(w: World): void {
  const t = w.s.talk
  if (!t || t.chooses || w.s.time - t.begun < LEAST) return
  const d = stepOf(w, t)
  t.begun = w.s.time
  if (++t.line < said(t, d).length) tell(w, t, d)
  else { t.line--; w.call(`${t.name}.next`, () => settle(w, t, d), {}) }
}
export function choose(w: World, n: number): void {
  const t = w.s.talk
  const all = choices(w)
  const c = all[n]
  if (!t?.chooses || !c) return
  w.story.add(w.s.time, `choice ${c.text}`, `the player chooses "${c.text}"`)
  if (c.do) w.call(`${t.name}.do`, c.do, {})
  if (w.s.talk === t) w.call(`${t.name}.next`, () => go(w, c.next), {})
}

/** Who speaks now, and what, and what the player can choose. */
export function dialogueFace(w: World): object | null {
  const t = w.s.talk
  if (!t) return null
  const [who, text] = said(t, stepOf(w, t))[t.line] ?? [null, ""]
  const x = who === null ? null : speakerOf(w, who)
  return { who: x ? w.labelOf(x) : "", by: who, text, choices: t.chooses ? choices(w).map((c, n) => ({ text: c.text, choose: () => choose(w, n) })) : [], next: () => goOn(w) }
}
export const speaks = (w: World, name: string): boolean => { const t = w.s.talk; return t !== null && !t.chooses && w.s.time - t.begun < 6 && said(t, stepOf(w, t))[t.line]?.[0] === name }

/** Lets whom the player talks to stand and look at them. Tells whether they do that, in place of their task. */
export function listens(w: World, p: PersonState, dt: number): boolean {
  if (w.s.talk?.with !== p.name) return false
  if (p.posture === "stands") { halt(p, dt); if (Math.hypot(p.speed, p.side) < 0.05) turn(p, headingTo(p.at, w.s.player.at), dt) }
  p.looks = w.eyes(w.s.player)
  return true
}
/** Where the camera is while they talk. */
export function overheard(w: World): Pose | null {
  const t = w.s.talk
  if (!t || flat(w.s.player.at, w.person(t.with)!.at) > NEAR || defOf(w, t.name).camera === "stays") return null
  const who = said(t, stepOf(w, t))[t.line]?.[0]
  const speaker = !t.chooses && who === "player" ? "player" : t.with
  return facing(w, speaker, speaker === "player" ? t.with : "player")
}
