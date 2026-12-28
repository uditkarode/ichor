/** A stand-in until the level part is in: everything at the start. */
import type { Files } from "./defs.js"
import type { Base } from "./handover.js"
import type { Q4, V3 } from "./host.js"
import type { Level } from "./map.js"
import type { Refusal } from "./refusal.js"
export interface Placed { at: V3; turn: Q4; heading: number }
export interface Laid { name: string; base: Base; map: Level; start: { at: V3; heading: number }; fill(sizes: Record<string, V3>, problems: Refusal[]): Map<string, Placed> }
export function levelOf(files: Files, name: string): Laid {
  const at: V3 = [0, 0, 2]
  return {
    name, base: { scene: "assets/honore/honore.gltf", look: {}, start: at, cuts: [], boxes: [], lamps: [] }, start: { at, heading: 0 },
    map: { at: () => at, spots: () => [], areaOf: () => null, isIn: () => false, before: () => null, resolve: () => ({ at, turn: [0, 0, 0, 1] }), sizeOf: () => [1, 1, 1] },
    fill: () => new Map(Object.keys(files.places.get(name)!.things).map((n, i) => [n, { at: [i * 0.8 - 1, 0, 4] as V3, turn: [0, 0, 0, 1] as Q4, heading: 0 }])),
  }
}
export function knownPlaces(_files: Files): { areas: Record<string, string[]>; surfaces: string[]; bases: string[] } {
  return { areas: { office: ["door"], bar: ["counter"], terrace: [], street: ["south"] }, surfaces: ["bar.counter"], bases: ["honore"] }
}
