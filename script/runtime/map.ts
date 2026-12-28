/** What the world asks about its place. level.ts makes one of these for each place. */
import type { Q4, V3 } from "./host.js"

export interface Level {
  /** The point of a spot or an area, or nothing when there is none of that name. */
  at(spot: string): V3 | null
  spots(): string[]
  areaOf(at: V3): string | null
  isIn(at: V3, area: string): boolean
  /** Where a thing or a character goes with a `Where`. */
  resolve(name: string, kind: string, where: Record<string, unknown>): { at: V3; turn: Q4 }
  /** Where someone stands who uses a thing or comes to a spot, on a side that they can get to from a point, or nothing for a
   * name that it does not have. */
  before(name: string, from?: V3): V3 | null
  /** A point of an area that nobody chose, on its floor, or nothing where no part of it is found. */
  anywhere(area: string, random: () => number): V3 | null
  /** Counts one more thing or character that relations can be about, with its number in the engine, and forgets it. */
  enter(name: string, kind: string, at: V3, heading: number, number: number): void
  leave(name: string): void
  /** Only what the place itself puts there. */
  anew(): void
  /** The size of a model. */
  sizeOf(model: string): V3
}
