import type { Worn } from "ichor"

export const COLORS = ["#1b191c", "#a33a32", "#2f5d50", "#c89a3a"] as const
export const PIECES = ["jeans", "tee", "jacket"] as const
export const OUTFITS: Readonly<Record<string, readonly string[]>> = { all: PIECES, light: ["jeans", "tee"], half: ["jeans"] }

/** Make the same outfit whether it came from a preset or putting individual pieces back on. */
export function outfit(names: readonly string[], color: number): Worn[] {
  return PIECES.filter(piece => names.includes(piece)).map(garment => {
    if (garment === "tee") return { garment, dye: COLORS[color]! }
    return { garment }
  })
}
