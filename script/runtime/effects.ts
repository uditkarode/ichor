/**
 * Effects by their names: how long each one lasts, how large it is, and the models of the pieces that fly in it. A world keeps of an
 * effect what is in `EffectState`, and app/effects.blood works out the picture from that. pkg/game/effects.blood has the light.
 */
import type { V3 } from "./host.js"
import type { ModelMade } from "./handover.js"
import { Refusal, unknown } from "./refusal.js"
import { unit } from "./vec.js"

interface Preset {
  about: string
  /** About how many meters it is across when nobody says it. */
  size: number
  /** For how many seconds more comes out of it, when it does not go on. */
  burst: number
  /** Seconds until the last of it is gone. */
  lasts: number
  /** Whether it can have another color. */
  colored?: boolean
  /** Whether it is as wide as the thing that it goes on at. */
  fits?: boolean
}

export const EFFECTS: Readonly<Record<string, Preset>> = {
  sparks: { about: "Glowing bits of metal that fly off, bounce and cool down. They light what is near for a moment", size: 1, burst: 0.04, lasts: 1.6 },
  embers: { about: "Glowing bits that rise slowly and go out, as over a fire", size: 0.5, burst: 0.8, lasts: 3.5, fits: true },
  splinters: { about: "Pieces of wood that fly, bounce and lie on the floor for some seconds", size: 0.8, burst: 0.03, lasts: 9 },
  chips: { about: "Crumbs of stone, brick or plaster that fly, bounce and lie on the floor for some seconds", size: 0.8, burst: 0.03, lasts: 9 },
  shards: { about: "Pieces of glass that fly, bounce and lie on the floor for some seconds", size: 0.8, burst: 0.03, lasts: 9 },
  drops: { about: "Drops of water that fly in arcs and end where they land", size: 0.6, burst: 0.08, lasts: 2 },
  dust: { about: "A cloud that spreads out, hangs in the air and thins out", size: 1, burst: 0.1, lasts: 4, colored: true },
  smoke: { about: "Dark smoke that rises, spreads and goes with the wind outside", size: 0.4, burst: 2, lasts: 6, colored: true, fits: true },
  steam: { about: "White steam that rises and is soon gone", size: 0.15, burst: 1.5, lasts: 2.2, colored: true, fits: true },
  fire: { about: "Flames with embers and a little smoke above them. They light what is around them, also for player.lit and world.light", size: 0.5, burst: 2.5, lasts: 6, fits: true },
}

/** An effect that goes on, or that some of is still to be seen. */
export interface EffectState {
  /** Tells it from all others, and is the seed for what differs from one to the next. */
  id: number
  name: string
  /** The thing that it stays with. `at` is beside the place of that one then, and turns with it. */
  thing: string | null
  at: V3
  toward: V3
  size: number
  color: string | null
  begun: number
  /** When nothing more comes out of it, or null while it goes on. */
  until: number | null
}
/** What a rule can say about an effect. */
export interface EffectLook { size?: number; color?: string; toward?: V3 }
/** An effect in a pose, with its place beside that of the thing. */
export interface PoseEffect extends EffectLook { name: string; at?: V3 }

/** Those that a world has at most. The oldest go first. */
export const MOST_EFFECTS = 48

/** How long what came out last is to be seen. */
export const isOver = (e: EffectState, time: number): boolean => e.until !== null && time > e.until + EFFECTS[e.name]!.lasts

/** `wide` is the width of the thing that it stays with. */
export function newEffect(name: string, look: EffectLook, more: Pick<EffectState, "id" | "thing" | "at" | "begun">, goesOn: boolean, wide?: number): EffectState {
  const p = Object.hasOwn(EFFECTS, name) ? EFFECTS[name] : undefined
  if (!p) throw unknown("effect", name, Object.keys(EFFECTS), { example: 'self.effect("sparks")' })
  if (look.color !== undefined && !p.colored) throw new Refusal(`${name} can't have another color`, { valid: Object.keys(EFFECTS).filter(n => EFFECTS[n]!.colored), example: 'self.effect("dust", { color: "#8a7a63" })' })
  if (look.color !== undefined && !/^#[0-9a-fA-F]{6}$/.test(look.color)) throw new Refusal(`"${look.color}" is no color, which is written as #rrggbb`, { example: `self.effect("${name}", { color: "#8a7a63" })` })
  const size = look.size ?? (p.fits && wide ? Math.max(wide * 0.8, 0.02) : p.size)
  if (!(size > 0 && size <= 20)) throw new Refusal(`the size of an effect is in meters, from 0.01 to 20, and not ${size}`, { example: `self.effect("${name}", { size: ${p.size} })` })
  const toward = look.toward && Math.hypot(...look.toward) > 0 ? unit(look.toward) : [0, 1, 0] as V3
  return { ...more, name, at: [...more.at], toward: [...toward], size, color: look.color ?? null, until: goesOn ? null : more.begun + p.burst }
}

/** How the flat side of a piece that broke off something looks. */
type Outline = readonly (readonly [number, number])[]
const sheet = (outline: Outline, depth: number, material: object | string): object[] => [{ outline, depth, round: Math.min(depth * 0.2, 0.0006), at: [0, 0, 0], material }]
const wood = { of: "pine", color: "#a87a4a", rough: 0.75 } as const
const stone = { of: "concrete", color: "#8f8a82", rough: 0.9 } as const

/** The models of the pieces that do not glow. They are one meter long here, so that their size is their length. */
const PIECES: Readonly<Record<string, object[]>> = {
  "splinter long": sheet([[-0.035, -0.5], [0.03, -0.42], [0.045, 0.1], [0.012, 0.5], [-0.01, 0.38], [-0.045, 0.2]], 0.05, wood),
  "splinter short": sheet([[-0.13, -0.5], [0.1, -0.36], [0.16, 0.22], [0.03, 0.5], [-0.09, 0.3]], 0.1, { ...wood, color: "#c39a66" }),
  "chip": [{ lathe: [[0.18, 0], [0.5, 0.18], [0.42, 0.52], [0.12, 0.68], [0, 0.7]], sides: 5, round: 0.02, oval: 0.8, at: [0, -0.35, 0], material: stone }],
  "crumb": [{ lathe: [[0.3, 0], [0.5, 0.3], [0.2, 0.75], [0, 0.8]], sides: 4, round: 0.02, at: [0, -0.4, 0], material: { ...stone, color: "#a9a49a" } }],
  "shard": sheet([[-0.32, -0.42], [0.38, -0.5], [0.06, 0.5]], 0.06, "glass"),
  "shard small": sheet([[-0.4, -0.3], [0.5, -0.16], [0.1, 0.45], [-0.34, 0.2]], 0.09, "glass"),
  "drop": [{ ball: 0.5, at: [0, -0.5, 0], material: { of: "glass", rough: 0.02 } }],
}
const PIECE = "piece of effect: "
/** The lamp that belongs to a fire or to sparks. Rays do not meet it, so only its light is seen. */
const LAMP = "lamp of effect"
/** How many of these a place has. */
const LAMPS = 4

/** What each place of a game with `effects: true` needs: models, the names of those that fly, and the lamp with how many there are. */
export const forEffects = (): { models: ModelMade[]; pieces: string[]; glows: { model: string; count: number } } => ({
  models: [
    ...Object.entries(PIECES).map(([name, parts]) => ({ name: PIECE + name, size: [1, 1, 1] as V3, file: null, turn: 0, parts })),
    { name: LAMP, size: [0.1, 0.1, 0.1], file: null, turn: 0, parts: [{ lathe: [[0, -0.05], [0.05, 0], [0, 0.05]], sides: 4, round: 0.0005, material: { color: "#ff9440", glow: 60000 } }] },
  ],
  pieces: Object.keys(PIECES).map(name => PIECE + name), glows: { model: LAMP, count: LAMPS },
})
/** What `ichor help effects` tells. */
export const effectsHelp = (): object => ({
  ok: true,
  about: "Sparks, dust, fire and the like by their names. self.effect(NAME) makes one at a thing or a person, world.effect(NAME, at) at a place, and both are over by themselves. In a pose, `effect: NAME` goes on for as long as the pose has it, on top of the thing and with it when it moves.",
  effects: Object.fromEntries(Object.entries(EFFECTS).map(([n, e]) => [n, `${e.about}. ${e.size} m across${e.fits ? ", or as wide as the thing in whose pose it is" : ""}, for ${e.burst + e.lasts >= 3 ? Math.round(e.burst + e.lasts) : Math.round((e.burst + e.lasts) * 10) / 10} s${e.colored ? ", and `color` changes its color" : ""}`])),
  how: "size: meters across. toward: the direction that most of it flies in, such as [0, 1, 0]. They only show: characters see through smoke, and a fire burns nobody unless a rule says so.",
  first: "effects: true in game.ts. The pieces and the lamps of effects are made when a place is loaded, so a game without that has none.",
  example: `// game.ts
effects: true,

// kinds/oil_drum.ts
export default kind({
  model: "oil_drum",
  state: { burns: true },
  hint: ({ self }) => self.burns ? "Put out the fire" : "Light a fire",
  pose: ({ self }) => ({ effect: self.burns ? "fire" : null }),
  on: {
    use({ self }) {
      self.burns = !self.burns
      if (!self.burns) self.effect("steam", { size: 0.5 })
    },
    hit({ self, speed }) { if (speed > 2) self.effect("sparks") },
  },
})`,
})
