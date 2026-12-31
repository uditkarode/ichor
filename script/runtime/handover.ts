/** What the scripts hand to the engine when a place is loaded, as JSON. The engine's side is app/game. */
import type { Wardrobe } from "./clothes.js"
import type { FileMaterials } from "./defs.js"
import { host } from "./host.js"
import type { Block, Q4, V3 } from "./host.js"

/** What the place stands on. It comes first, and all questions in host.ts are about the world with it in place. */
export interface Base {
  /** A glTF file, or nothing for an open floor below the sky. */
  scene: string | null
  /** Whether that file is in assets/ of the game. */
  own: boolean
  /** What the game says about the materials of that file, and the nodes in it that nobody shall see. */
  said: SaidMade[]
  hidden: string[]
  cloth_boxes?: readonly { at: V3; size: V3; turn?: number; rough?: number }[]
  /** What one hears outside in it, or an empty text where its file says that. */
  outside: string
  look: object
  /** Where the player begins. The walkable ground is found from here. */
  start: V3
  /** Boxes in which the scene's own triangles are taken away, for doorways in its walls. */
  cuts: Block[]
  /** Doorways that someone can walk through, with the way through along the depth. The ground is as wide there as a body needs. */
  doorways: Block[]
  /** Walls, floors, ceilings and what else a room is made of. They are solid. */
  /** `thin` ones are only seen, those of a `floor` are laid as one, and boards run along x of the block, or along its z. */
  boxes: { block: Block; material: string; thin?: boolean; floor?: boolean; along_z?: boolean; pane?: boolean }[]
  /** Lamps of rooms: balls of glass with their light in lumen, and how many meters above their middle the ceiling is that they hang from. */
  lamps: { at: V3; lumen: number; hangs: number }[]
  /** What the game calls a material of its own. */
  materials?: MaterialMade[]
  /** The open ground that the place declares. */
  land?: LandMade
  /** Boxes on open ground in which no plant stands: five numbers for each, which are x, z, half its size along each side and how it is turned. */
  clear: number[]
  /** The spots of all areas, three numbers for each. The walkable ground is found from these too, so that people can walk where no way leads from the start. */
  spots: number[]
  /** What the scene loses, and the roofs of rooms. */
  gone: GoneMade[]
  roofs: RoofMade[]
}
/** A thing of the scene that the place takes away: its object in the file, and the block that it is in. */
export interface GoneMade { of: string; block: Block }
/** `at` is the middle of the top of the walls, `half` half of their size along the ridge and across it, and `high` how far the roof rises. */
export interface RoofMade { at: V3; half: [number, number]; turn: number; high: number; eaves: number; hip: boolean; material: string; gable: string }

/** The land of a place, as pkg/scene/land.blood reads it. */
export interface LandMade {
  size: number
  ground: string
  rough: number
  seed: number
  beyond: string
  snow: number | null
  shapes: LandShapeMade[]
  heights: number[]
  plants: PlantsMade[]
}
export interface LandShapeMade { name: string; is: string; line: number[]; wide: number; high: number; soft: number; height: number | null; of: string; side: number }
export interface PlantsMade { name: string; kind: string; on: string[]; from_to: number[]; every: number; least: number; most: number; away: { of: string; meters: number }[]; groups: number; dense: boolean; color: string | null }

/** What a game says about a material of a file by its name there, as pkg/scene/stated.blood reads it. Pictures are paths in assets/. */
export interface SaidMade { name: string; is: string; like: string; fabric: string; threads: string; bolt: readonly number[]; thin: boolean; pictures: Readonly<Record<string, string>>; normal: string; alpha: string; bright: number; vertex_colors: boolean }
export const saidOf = (materials: FileMaterials = {}): SaidMade[] => Object.entries(materials).map(([name, m]) => ({ name, is: m.is ?? "", like: m.like ?? "", fabric: m.fabric ?? "", threads: m.threads ?? "", bolt: m.bolt ?? [], thin: m.thin ?? false, pictures: m.pictures ?? {}, normal: m.normal ?? "", alpha: m.alpha ?? "", bright: m.bright ?? 1, vertex_colors: m.vertex_colors ?? true }))

/** A material of the game. What it leaves out is that of `of`. */
export interface MaterialMade {
  name: string
  of: string | null
  /** A folder in assets/ with its pictures. */
  pictures: string | null
  wide: number | null
  color: string | null
  rough: number | null
  metal: boolean | null
  fabric: string | null
  thin: boolean
  glow: number | null
  beam: number | null
  grain: boolean | null
  grip: number | null
  like: string | null
}

/** How a hand has a thing: see `Load` in pkg/people/hands.blood. `thumb` is the way to the side of it that is at the thumb, `palm` to the one of
 * something flat that lies on the palm, `at` a point of its model, and `rim` how wide the opening is that one drinks from, or 0. */
export interface HoldMade { grip: string; thumb: V3; palm: V3 | null; at: V3 | null; thick: number | null; raised: boolean; rim: number }

/** Things and characters in the order that the host's numbers count them in. */
/** Those with `spare` are not in the world until a rule spawns them, and come after all others. */
export interface Filling {
  models: ModelMade[]
  things: { name: string; kind: string; model: string; spare?: boolean; body: "still" | "loose" | "thin" | "flying"; /** What its kind says of these, which goes before what its models say. */ weight: number | null; made_of: string | null; /** For what goes into a hand, one for each of `forms`. */ holds: HoldMade[]; worn: { on: string; shift: V3; long: boolean } | null; at: V3; turn: Q4; shown: boolean; /** The models that a pose can show it with, its own first. */ forms: string[]; /** For what drives: see `Drives` in pkg/game/machines.blood. */ drives?: object }[]
  people: { name: string; kind: string; figure: string; /** Meters that they are high when they stand. */ tall: number; at: V3; heading: number; spare?: boolean; /** What they can come to wear. */ wardrobe?: Wardrobe }[]
  /** The figure of the player, or nothing for a player whose body is not shown. */
  player: string | null
  player_wardrobe?: Wardrobe
  /** The models that there can be copies of: those that kinds show, and the pieces of effects. */
  copied: string[]
  /** The lamp of effects, with how many there are of it. */
  glows?: { model: string; count: number }
}

/** A model that things use. Those with neither a file nor parts are in the library under their name. */
export interface ModelMade {
  name: string
  size: V3
  file: string | null
  /** Degrees that the file is turned by, clockwise from above. */
  turn: number
  /** What the game says about the materials of the file, the nodes in it that nobody shall see, and the clips that `play` runs. */
  said?: SaidMade[]
  hidden?: readonly string[]
  clips?: readonly string[]
  parts: object[] | null
  /** What it says of itself: kilograms, and what most of it is made of. */
  weight?: number | null
  made_of?: string | null
  /** Whether it is a bottle, a glass or the like: see `Object.vessel` in pkg/scene/objects.blood. */
  vessel?: boolean
  /** The model before it in the list that this one is, without any glow. There is no such model when that one has no glow either. */
  off?: string
  /** For a cloth: meters across and along its warp, whether it begins upright, and the lines on it that each fastening closes, eight numbers for each. */
  cloth?: { /** Those that its pose can ask for. */ fabrics: string[]; size: [number, number]; upright: boolean; fabric: string; color: string; settled: number; hem: number; points_apart?: number; fastens: number[][]; /** For a garment: its name, and the figure that it is cut for. */ garment?: string; figure?: string }
  /** Its wheels, which turn, and more parts beside those of its file. */
  wheels?: { at: V3; radius: number; wide: number }[]
  more?: object[]
}

/** What the model of a thing is called while its lamps are off. */
export const unlit = (model: string): string => `${model} (off)`
/** Shows a thing with its model and with its lamps on or off, which is the same for a model without lamps. Tells whether it can have that model. */
export const showModel = (t: { slot: number; model: string; lit: boolean }): boolean => (!t.lit && host.model(t.slot, unlit(t.model))) || host.model(t.slot, t.model)
