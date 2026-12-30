import { each, model, type Color, type Part } from "ichor"

const [w, h, d] = [2.4, 0.014, 1.6]
const wool = (color: Color) => ({ of: "cloth", color }) as const
/** A frame of a color, so many meters inside of the edge. */
const frame = (from: number, to: number, y: number, color: Color): Part => ({
  outline: [[-1.14 + from, -0.8 + from], [1.14 - from, -0.8 + from], [1.14 - from, 0.8 - from], [-1.14 + from, 0.8 - from]],
  holes: [[[-1.14 + to, -0.8 + to], [1.14 - to, -0.8 + to], [1.14 - to, 0.8 - to], [-1.14 + to, 0.8 - to]]],
  depth: 0.003, corners: 0.002, round: 0.001, at: [0, y, 0], turn: [0, 90, 0], material: wool(color),
})
const diamond = (r: number, y: number, color: Color): Part => ({ outline: [[-r * 1.5, 0], [0, -r], [r * 1.5, 0], [0, r]], depth: 0.003, corners: 0.002, round: 0.001, at: [0, y, 0], turn: [0, 90, 0], material: wool(color) })

export default model({
  size: [w, h, d],
  weight: 9,
  made_of: "fabric",
  stands: "rug",
  body: "thin",
  words: "carpet, persian rug, red carpet, floor mat, mat",
  parts: [
    { box: [2.28, 0.0095, d], round: 0.004, material: wool("#5c1f1b") },
    frame(0.05, 0.075, 0.0093, "#c2a672"),
    frame(0.085, 0.215, 0.0091, "#1f2c3f"),
    frame(0.225, 0.25, 0.0093, "#c2a672"),
    // Small diamonds all along the border.
    each([-1, 1], z => each(17, i => ({ parts: [diamond(0.032, 0.0101, i % 2 === 0 ? "#b5823f" : "#8f3028"), diamond(0.013, 0.0111, "#d8c79c")], at: [(i - 8) * 0.1225, 0, z * 0.65] }))),
    each([-1, 1], x => each(9, i => ({ parts: [diamond(0.032, 0.0101, i % 2 === 0 ? "#8f3028" : "#b5823f"), diamond(0.013, 0.0111, "#d8c79c")], at: [x * 0.99, 0, (i - 4) * 0.1225], turn: [90, 0, 0] }))),
    // The middle, with quarters of it in the corners.
    diamond(0.47, 0.0089, "#c2a672"), diamond(0.445, 0.0096, "#1f2c3f"), diamond(0.33, 0.0103, "#a4552f"), diamond(0.31, 0.011, "#d8c79c"), diamond(0.215, 0.0115, "#5c1f1b"), diamond(0.1, 0.012, "#c2a672"), diamond(0.06, 0.0124, "#1f2c3f"),
    each([-1, 1], x => each([-1, 1], z => [
      { outline: [[x * 0.885, z * 0.545], [x * 0.885, z * 0.2], [x * 0.38, z * 0.545]], depth: 0.003, corners: 0.002, round: 0.001, at: [0, 0.0089, 0], turn: [0, 90, 0], material: wool("#c2a672") },
      { outline: [[x * 0.885, z * 0.545], [x * 0.885, z * 0.23], [x * 0.424, z * 0.545]], depth: 0.003, corners: 0.002, round: 0.001, at: [0, 0.0096, 0], turn: [0, 90, 0], material: wool("#1f2c3f") },
      { parts: [diamond(0.045, 0.0106, "#b5823f"), diamond(0.02, 0.0115, "#d8c79c")], at: [x * 0.77, 0, z * 0.455] },
      { parts: [diamond(0.036, 0.0099, "#c2a672"), diamond(0.018, 0.0106, "#1f2c3f")], at: [x * 0.6, 0, z * 0.12] },
    ])),
    // Fringes at both ends.
    each([-1, 1], x => each(78, i => ({ tube: [[x * 1.135, 0.006, 0], [x * 1.16, 0.0045, Math.sin(i * 9.1) * 0.003], [x * (1.188 + Math.sin(i * 5.7) * 0.008), 0.0022, Math.sin(i * 3.7) * 0.009]], radius: 0.0027, at: [0, 0, (i - 38.5) * 0.0203], material: wool("#cfc3a4") }))),
  ],
})
