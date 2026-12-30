import { each, model } from "ichor"

const tin = { of: "iron", color: "#6e1f17", rough: 0.4 } as const

export default model({
  size: [0.17, 0.27, 0.17],
  hold: { grip: "handle", at: [0, 0.267, 0.006], thumb: "left", thick: 0.011, raised: true },
  weight: 1.1,
  made_of: "metal",
  stands: "floor",
  words: "oil lamp, storm lantern, hand lamp, camping lantern, kerosene lamp",
  vessel: true,
  parts: [
    // The tank with its cap, and the burner.
    { lathe: [[0.066, 0], [0.071, 0.004], [0.071, 0.032], [0.06, 0.044], [0.036, 0.05], [0.036, 0.058], [0, 0.058]], round: 0.003, material: tin },
    { lathe: [[0.013, 0], [0.013, 0.01], [0.01, 0.013], [0, 0.013]], at: [0.046, 0.044, -0.02], material: "brass" },
    { lathe: [[0.034, 0.056], [0.042, 0.06], [0.042, 0.066], [0.03, 0.074], [0.014, 0.082], [0.011, 0.088]], material: "brass" },
    each(18, i => ({ parts: [{ cylinder: [0.0016, 0.004], at: [0, 0.062, -0.0405], turn: [0, -90, 0], material: { color: "#120c05" } }], turn: [i * 20, 0, 0] })),
    // The flame behind a belly of glass.
    { lathe: [[0.004, 0.086], [0.0095, 0.1], [0.0075, 0.118], [0, 0.142]], material: { color: "#ffb45a", glow: 90000 } },
    { lathe: [[0.034, 0.066], [0.044, 0.084], [0.049, 0.11], [0.042, 0.142], [0.031, 0.168], [0.0294, 0.168], [0.0404, 0.142], [0.0474, 0.11], [0.0424, 0.084], [0.0324, 0.066], [0.034, 0.066]], round: 0.0004, material: "glass" },
    each([45, 135, 225, 315], a => ({ parts: [{ tube: [[0, 0.064, -0.041], [0, 0.085, -0.053], [0, 0.11, -0.0575], [0, 0.14, -0.05], [0, 0.166, -0.037]], radius: 0.0011, material: "steel" }], turn: [a, 0, 0] })),
    { ring: [0.0585, 0.0011], at: [0, 0.109, 0], material: "steel" },
    // The chimney, and the tubes at the sides that carry it.
    { lathe: [[0.04, 0.163], [0.043, 0.167], [0.043, 0.175], [0.031, 0.182], [0.026, 0.2], [0.035, 0.206], [0.035, 0.212], [0.024, 0.224], [0.012, 0.23], [0, 0.231]], round: 0.0015, material: tin },
    each([-1, 1], x => [
      { tube: [[x * 0.058, 0.03, 0], [x * 0.078, 0.052, 0], [x * 0.0785, 0.14, 0], [x * 0.07, 0.186, 0], [x * 0.026, 0.197, 0]], radius: 0.0062, material: tin },
      { ring: [0.005, 0.0013], at: [x * 0.079, 0.177, 0], turn: [90, 90, 0], material: "steel" },
    ]),
    // The handle stands up.
    { tube: [[-0.081, 0.178, 0], [-0.08, 0.23, 0.004], [-0.035, 0.267, 0.006], [0.035, 0.267, 0.006], [0.08, 0.23, 0.004], [0.081, 0.178, 0]], radius: 0.0016, material: "steel" },
    { cylinder: [0.0052, 0.06], round: 0.001, at: [0.03, 0.2655, 0.006], turn: [0, 0, 90], material: "oak" },
  ],
})
