import { model } from "ichor"
import type { Color, Model, Part } from "ichor"

const COLORS: readonly Color[] = ["#1d2f4a", "#1f1f22", "#6d1f1a", "#2d4a34", "#1f1f22", "#8a6a2c", "#1d2f4a", "#59595c"]
const WIDE = 0.96
const DEEP = 0.34
const BOARDS = [0.08, 0.46, 0.84, 1.22, 1.6]

/** Folders side by side on a board, with a gap where one is missing. */
const row = (y: number, count: number, first: number): Part[] => Array.from({ length: count }, (_, i) => i)
  .filter(i => (i * 7 + first) % 9 !== 4)
  .flatMap((i): Part[] => {
    const x = -WIDE / 2 + 0.085 + i * 0.075
    const back = ((i * 5 + first) % 4) * 0.006
    return [
      { box: [0.069, 0.31, 0.26], round: 0.002, at: [x, y, 0.01 + back], material: { color: COLORS[(i * 3 + first) % COLORS.length]!, rough: 0.6 } },
      { box: [0.046, 0.11, 0.002], at: [x, y + 0.15, -0.121 + back], material: "paper" },
      { cylinder: [0.011, 0.002], at: [x, y + 0.05, -0.121 + back], turn: [0, 90, 0], material: "steel" },
    ]
  })

export const shelf = (inside: readonly Part[]): Model => model({
  size: [WIDE, 1.98, DEEP],
  made_of: "wood",
  parts: [
    { box: [0.025, 1.98, DEEP], at: [-WIDE / 2 + 0.0125, 0, 0], material: "oak" },
    { box: [0.025, 1.98, DEEP], at: [WIDE / 2 - 0.0125, 0, 0], material: "oak" },
    { box: [WIDE - 0.05, 1.98, 0.012], at: [0, 0, DEEP / 2 - 0.006], material: "oak" },
    { box: [WIDE - 0.05, 0.06, 0.02], at: [0, 0, -DEEP / 2 + 0.03], material: "oak" },
    ...[...BOARDS.map(y => y - 0.025), 1.955].map((y): Part => ({ box: [WIDE - 0.05, 0.025, DEEP - 0.012], at: [0, y, -0.006], material: "oak" })),
    ...inside,
  ],
})

export { row, BOARDS }
export default shelf(BOARDS.flatMap((y, i) => row(y, i === 1 ? 8 : 11, i * 3 + 1)))
