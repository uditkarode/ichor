import { model } from "ichor"

const gold = { color: "#d39a2c", rough: 0.24, metal: true } as const

export default model({
  size: [0.075, 0.038, 0.26],
  hold: { grip: "around", thumb: "back" },
  weight: 12.5,
  made_of: "metal",
  stands: "floor",
  body: "thin",
  words: "gold ingot, bullion, gold, treasure",
  parts: [
    // Narrower at the top, as it came out of its mold, with stamps in a frame.
    { outline: [[-0.0375, 0], [0.0375, 0], [0.0305, 0.037], [-0.0305, 0.037]], depth: 0.26, corners: 0.004, round: 0.006, material: gold },
    { outline: [[-0.0235, -0.094], [0.0235, -0.094], [0.0235, 0.094], [-0.0235, 0.094]], holes: [[[-0.021, -0.0915], [0.021, -0.0915], [0.021, 0.0915], [-0.021, 0.0915]]], depth: 0.0018, corners: 0.004, round: 0.0006, at: [0, 0.0369, 0], turn: [0, 90, 0], material: gold },
    { parts: [
      { text: "FINE GOLD", height: 0.0135, at: [0, 0.006, 0], material: { of: "brass", color: "#7a5312", rough: 0.5 } },
      { text: "999.9   12.5 KG", height: 0.0095, at: [0, -0.0135, 0], material: { of: "brass", color: "#7a5312", rough: 0.5 } },
    ], at: [0, 0.0369, 0], turn: [90, 90, 0] },
  ],
})
