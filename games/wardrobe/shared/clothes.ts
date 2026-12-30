import type { Wear } from "ichor"

/** Whole outfits by the keys that put them on. */
export const OUTFITS: Readonly<Record<string, readonly Wear[]>> = { all: ["jeans", "tee", "jacket"], light: ["jeans", "tee"], half: ["jeans"] }
/** What a key takes off or puts on by itself. */
export const PIECES = ["jeans", "tee", "jacket"] as const
export const COLORS = ["#d8d2c4", "#a33a32", "#2f5d50", "#c89a3a"] as const
