import { each, model } from "ichor"

const gold = "brass"

export default model({
  size: [0.032, 0.0026, 0.032],
  hold: { grip: "flat", at: [0, 0.0013, 0], thumb: "back", palm: "bottom" },
  weight: 0.015,
  made_of: "metal",
  stands: "floor",
  body: "thin",
  words: "gold coin, token, golden coin, money",
  parts: [
    // The rim with its fine cuts, a ring of beads, and a crown.
    { lathe: [[0.0152, 0], [0.0159, 0.0004], [0.0159, 0.0022], [0.0152, 0.0026], [0.0138, 0.0026], [0.0134, 0.0021]], round: 0.0002, material: gold },
    { cylinder: [0.0135, 0.0003], at: [0, 0.0019, 0], material: { of: "brass", color: "#6e5220", rough: 0.6 } },
    each(72, i => ({ parts: [{ box: [0.0007, 0.0018, 0.0003], at: [0, 0.0004, -0.0159], material: gold }], turn: [i * 5, 0, 0] })),
    each(36, i => ({ parts: [{ ball: [0.0011, 0.0008, 0.0011], at: [0, 0.0018, -0.0122], material: gold }], turn: [i * 10, 0, 0] })),
    { outline: [[-0.0066, -0.0042], [0.0066, -0.0042], [0.0085, 0.0052], [0.0042, 0.0016], [0, 0.0072], [-0.0042, 0.0016], [-0.0085, 0.0052]], depth: 0.0011, round: 0.0003, at: [0, 0.0022, -0.0005], turn: [0, 90, 0], material: gold },
    each([[0.0085, 0.0056], [0, 0.0076], [-0.0085, 0.0056]] as const, ([x, z]) => ({ ball: [0.0019, 0.0012, 0.0019], at: [x, 0.0019, z - 0.0005], material: gold })),
    { box: [0.0138, 0.001, 0.0013], round: 0.0003, at: [0, 0.0019, -0.0059], material: gold },
  ],
})
