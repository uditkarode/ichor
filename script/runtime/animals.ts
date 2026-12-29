/**
 * What is different for animals: characters whose figure has a body of its own, which `ichor add character` or tools/animals.py
 * made. Their sizes, speeds and movements come from the figure, and they take things with the mouth.
 */
import type { V3 } from "./host.js"
import { Refusal, unknown } from "./refusal.js"
import type { Library } from "./library.js"
import type { PersonState, World } from "./world.js"
import { clamp } from "./vec.js"

export interface AnimalBody {
  /** Meters: how high the eyes and the shoulders are, how long and wide the body is, and from its middle to the mouth. */
  eyes: number
  tall: number
  long: number
  wide: number
  mouth: number
  /** Seconds of each clip that the figure has, and meters a second of those that walk or run. */
  does: Record<string, number>
  speeds: Record<string, number>
}

/** What every animal can do with `act`, with a clip or without one, and its seconds. */
export const ANIMAL_ACTS: Record<string, number> = {
  eat: 5, drink: 4, sniff: 3, bark: 1.4, howl: 4, attack: 0.9, shake: 1.6, wag: 2.5, sit: 6, lie: 10, sleep: 20, die: 3,
}
/** Those that others hear. */
export const CALLS = new Set(["bark", "howl"])
const GAITS = new Set(["walk", "trot", "run", "creep", "swim", "fly"])

/** The body of someone who is an animal, or null for a person. */
export const bodyOf = (w: World, p: PersonState): AnimalBody | null => (p === w.s.player ? null : w.files.animals?.[w.characterOf(p).figure] ?? null)

/** The names of all clips of animals that `act` can play. */
export const clipsOf = (animals: Record<string, AnimalBody>): string[] =>
  [...new Set(Object.values(animals).flatMap(b => Object.keys(b.does)))].filter(n => !GAITS.has(n)).sort()

/** Seconds of something that an animal does. Refuses what it can't do. */
export function actOf(body: AnimalBody, name: string): number {
  const own = Object.keys(body.does).filter(n => !GAITS.has(n))
  if (!(name in ANIMAL_ACTS) && !own.includes(name)) throw unknown("movement of an animal", name, [...new Set([...Object.keys(ANIMAL_ACTS), ...own])])
  return ANIMAL_ACTS[name] ?? body.does[name]!
}

/** Meters a second of a body that walks, runs or creeps, when the character does not say. */
export function speedsOf(body: AnimalBody): { walk: number; trot: number; run: number; sneak: number } {
  const size = Math.sqrt(9.81 * body.tall)
  const walk = body.speeds["walk"] ?? size * 0.35
  return { walk: Math.max(walk, size * 0.35), trot: body.speeds["trot"] ?? walk * 1.6, run: Math.max(body.speeds["run"] ?? 0, size * 2.2), sneak: body.speeds["creep"] ?? walk * 0.7 }
}
/** The pace of an animal that follows someone: theirs, and more the farther they are ahead. */
export const alongside = (theirs: number, ahead: number, slow: number, fast: number): number => clamp(theirs + ahead * 1.5, slow, fast)

/** How high the eyes of an animal are. */
export const eyesOf = (p: PersonState, body: AnimalBody): number =>
  p.posture === "lies" || p.act?.name === "lie" || p.act?.name === "sleep" ? body.eyes * 0.35 : p.sneaks ? body.eyes * 0.8 : body.eyes

/** Meters over the ground from the middle of an animal to something that its mouth goes to. */
export const mouthOff = (body: AnimalBody, height: number): number => body.mouth * (height < body.eyes * 0.5 ? 0.85 : 1)
/** Half the room that it takes. */
export const roomOf = (body: AnimalBody): V3 => [body.wide / 2, body.eyes / 2, body.long * 0.4]

export const noHands = (p: PersonState, what: string): Refusal =>
  new Refusal(`${p.name} is an animal and can't ${what}`, { valid: ["pickUp", "putDown", "handOver", "act"], example: 'self.pickUp("stick")' })

const DOG = `// kinds/dog.ts
export default character({
  figure: "dog",
  state: { doing: "heel" },
  notices: ["stranger"],
  on: {
    start({ self, player }) { self.follow(player) },
    use({ self, player }) {
      self.doing = self.doing === "sit" ? "heel" : "sit"
      if (self.doing === "sit") self.sit()
      else self.follow(player)
    },
    see({ self, who }) { if (who.kind === "stranger") self.act("bark", { at: who }) },
  },
})`

/** What `ichor help animals` tells. */
export function animalTopic(library: Library): object {
  const tenth = (n: number): number => Math.round(n * 10) / 10
  return {
    ok: true,
    about: "A character whose figure is an animal. All tasks and rules of characters work: goTo, follow, flee, patrol, lookAt, see, hear. It goes at the speeds of its body, trots when it has far to go, and keeps up with whom it follows. Its eyes are as high as its head.",
    animals: Object.fromEntries(Object.entries(library.animals).map(([name, b]) => {
      const { walk, trot, run } = speedsOf(b)
      return [name, { shoulders: `${tenth(b.tall)} m high`, walk: tenth(walk), trot: tenth(trot), run: tenth(run), clips: Object.keys(b.does).filter(n => !GAITS.has(n)) }]
    })),
    act: `self.act(NAME, { at, seconds }) with ${Object.keys(ANIMAL_ACTS).join(", ")}, or a clip of its own. Others hear bark and howl.`,
    sit: "self.sit() without a chair. It stays there until a task needs it to stand. bark, howl and wag go on while it sits.",
    things: "pickUp, putDown and handOver use the mouth. Animals do not throw or knock.",
    more: "ichor add character from=horse.glb game=FOLDER moves=animal makes one out of a model with bones. What its clips do comes from their names and from how they move, and what it lacks is lent or made. Look at the sheet that the answer names.",
    example: DOG,
  }
}
