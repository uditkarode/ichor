import { each, model } from "ichor"

const [w, h, d] = [0.6, 0.4, 0.05]
const metal = { color: "#a6a8a7", rough: 0.42, metal: true } as const

export default model({
  size: [w, h, d],
  weight: 2,
  made_of: "metal",
  stands: "wall",
  words: "air vent, air duct, ventilation grille, ventilation shaft, grate, air grille",
  parts: [
    // A frame with slats that lean, and the dark of the duct behind them.
    { outline: [[-w / 2, 0], [w / 2, 0], [w / 2, h], [-w / 2, h]], holes: [[[-w / 2 + 0.036, 0.036], [w / 2 - 0.036, 0.036], [w / 2 - 0.036, h - 0.036], [-w / 2 + 0.036, h - 0.036]]], depth: 0.012, corners: 0.004, round: 0.003, at: [0, 0, d / 2 - 0.02], material: metal },
    { outline: [[-w / 2 + 0.03, 0.03], [w / 2 - 0.03, 0.03], [w / 2 - 0.03, h - 0.03], [-w / 2 + 0.03, h - 0.03]], holes: [[[-w / 2 + 0.0355, 0.0355], [w / 2 - 0.0355, 0.0355], [w / 2 - 0.0355, h - 0.0355], [-w / 2 + 0.0355, h - 0.0355]]], depth: 0.034, corners: 0.002, round: 0.0008, at: [0, 0, d / 2 - 0.028], material: metal },
    { box: [w - 0.06, h - 0.06, 0.003], at: [0, 0.03, d / 2 - 0.0015], material: { color: "#040404", rough: 0.95 } },
    each(12, i => ({ parts: [{ box: [w - 0.07, 0.0022, 0.034], round: 0.0008, material: metal }], at: [0, 0.0545 + i * 0.0265, d / 2 - 0.024], turn: [0, 38, 0] })),
    { box: [0.006, h - 0.07, 0.004], round: 0.001, at: [0, 0.035, d / 2 - 0.009], material: metal },
    each([-1, 1], x => each([0.018, h - 0.018], y => ({ parts: [
      { lathe: [[0.0075, 0], [0.007, 0.0018], [0.004, 0.003], [0, 0.0033]], material: "steel" },
      each([0, 90], a => ({ box: [0.0075, 0.0005, 0.0014], at: [0, 0.0029, 0], turn: [a + x * 20, 0, 0], material: { color: "#111111" } })),
    ], at: [x * (w / 2 - 0.018), y, d / 2 - 0.0258], turn: [0, -90, 0] }))),
  ],
})
