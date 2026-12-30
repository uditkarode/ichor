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
  /** How high the eyes are while it does that. */
  low: { creep: number; lie: number; sleep: number; die: number }
  /** Seconds of each clip that `act` can play, and how fast it goes in meters a second when its character does not say. */
  does: Record<string, number>
  speeds: { walk: number; trot: number; run: number; creep: number }
}

/** What every animal can do with `act`, with a clip or without one, and its seconds. */
export const ANIMAL_ACTS: Record<string, number> = {
  eat: 5, drink: 4, sniff: 3, bark: 1.4, howl: 4, attack: 0.9, shake: 1.6, wag: 2.5, sit: 6, lie: 10, sleep: 20, die: 3,
}
/** Those that others hear. */
export const CALLS = new Set(["bark", "howl"])

/** The body of someone who is an animal, or null for a person. */
export const bodyOf = (w: World, p: PersonState): AnimalBody | null => (p === w.s.player ? null : w.files.animals?.[w.characterOf(p).figure] ?? null)

/** The names of all clips of animals that `act` can play. */
export const clipsOf = (animals: Record<string, AnimalBody>): string[] =>
  [...new Set(Object.values(animals).flatMap(b => Object.keys(b.does)))].sort()

/** Seconds of something that an animal does. Refuses what it can't do. */
export function actOf(body: AnimalBody, name: string): number {
  const own = Object.keys(body.does)
  if (!(name in ANIMAL_ACTS) && !own.includes(name)) throw unknown("movement of an animal", name, [...new Set([...Object.keys(ANIMAL_ACTS), ...own])])
  return ANIMAL_ACTS[name] ?? body.does[name]!
}

/** Meters a second of a body that walks, runs or creeps, when the character does not say. */
export const speedsOf = ({ speeds: { walk, trot, run, creep } }: AnimalBody): { walk: number; trot: number; run: number; sneak: number } => ({ walk, trot, run, sneak: creep })
/** The pace of an animal that follows someone: theirs, and more the farther they are ahead. */
export const alongside = (theirs: number, ahead: number, slow: number, fast: number): number => clamp(theirs + ahead * 1.5, slow, fast)

/** How high the eyes of an animal are. */
export const eyesOf = (p: PersonState, body: AnimalBody): number =>
  p.posture === "lies" ? body.low.die : p.act?.name === "lie" || p.act?.name === "sleep" ? body.low[p.act.name] : p.sneaks ? body.low.creep : body.eyes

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
      const { walk, trot, run } = b.speeds
      return [name, { shoulders: `${tenth(b.tall)} m high`, walk: tenth(walk), trot: tenth(trot), run: tenth(run), clips: Object.keys(b.does) }]
    })),
    act: `self.act(NAME, { at, seconds }) with ${Object.entries(ANIMAL_ACTS).map(([n, s]) => `${n} (${s} s)`).join(", ")}, or a clip of its own, once. Without seconds it takes as long as it says here. Others hear bark and howl.`,
    sit: "self.sit() without a chair. It stays there until a task needs it to stand. bark, howl and wag go on while it sits.",
    things: "pickUp, putDown and handOver use the mouth. Animals do not throw or knock.",
    more: "ichor add character horse.glb name=horse game=FOLDER moves=animal makes one out of a glTF model with bones. horse.animal.json beside the model says all about it: which way it looks, how high its shoulders are, which bone is which, what each material is, what each clip does, whether it loops how fast it goes and whether its ground is where its feet are or where the file has it, what it borrows from another animal, and its speeds. The first time that file is missing: the command writes it with empty fields, and answers what belongs there, what the model has to choose from, and with pictures of its bones and clips. Fill it in and run the command again. Then look at the sheet that the answer names. Each material needs the picture of its color, and `notes` in the answer lists what else of the model was left out. The files of the animals here are in tools/labels/animals.",
    example: DOG,
  }
}
