import { model } from "ichor"
import type { Color, Part } from "ichor"

const black = { of: "steel", color: "#17181a", rough: 0.45 } as const

/** A small black spotlight under the ceiling. `down` is how many degrees its beam goes below the horizon. */
export const spot = (down: number, beam: number, glow: number, color: Color = "#ffd9a6") => {
  const head: readonly Part[] = [
    { cylinder: [0.055, 0.17], round: 0.004, at: [0, 0, 0], material: black },
    { box: [0.08, 0.004, 0.08], round: 0, at: [0, -0.005, 0], material: { color, glow, beam } },
  ]
  return model({
    size: [0.14, 0.24, 0.24],
    parts: [
      { cylinder: [0.035, 0.03], round: 0.003, at: [0, 0.21, 0], material: black },
      { cylinder: [0.008, 0.1], at: [0, 0.12, 0], material: black },
      { parts: head, at: [0, 0.1, 0], turn: [0, 90 - down, 0] },
    ],
  })
}
