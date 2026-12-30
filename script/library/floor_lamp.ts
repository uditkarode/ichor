import { each, model } from "ichor"

export default model({
  size: [0.42, 1.62, 0.42],
  hold: { grip: "around", at: [0, 1, 0], thumb: "top", thick: 0.022 },
  weight: 5,
  made_of: "metal",
  stands: "floor",
  words: "standing lamp, floor light, living room lamp, lamp",
  parts: [
    { lathe: [[0.145, 0], [0.145, 0.012], [0.135, 0.02], [0.05, 0.028], [0.018, 0.045], [0.013, 0.07]], round: 0.003, material: "brass" },
    { cylinder: [0.0105, 1.25], at: [0, 0.05, 0], material: "brass" },
    each([0.42, 0.84], y => ({ lathe: [[0.0105, 0], [0.015, 0.006], [0.015, 0.014], [0.0105, 0.02]], at: [0, y, 0], material: "brass" })),
    // The bulb in its socket, below a shade of cloth that light goes through.
    { lathe: [[0.02, 1.29], [0.02, 1.35], [0.016, 1.355]], material: { of: "plastic", color: "#1a1a1a" } },
    { lathe: [[0.014, 1.352], [0.016, 1.375], [0.032, 1.41], [0.034, 1.432], [0.022, 1.462], [0, 1.472]], material: { color: "#fff0d8", glow: 60000 } },
    { lathe: [[0.21, 1.3], [0.155, 1.6], [0.1535, 1.6], [0.2085, 1.3], [0.21, 1.3]], round: 0.0004, material: { of: "cloth", color: "#e8d9b8", glow: 1700 } },
    each([[0.2095, 1.302], [0.1545, 1.598]], ([r, y]) => ({ ring: [r, 0.0022], at: [0, y - 0.0022, 0], material: "brass" })),
    each(3, i => ({ parts: [{ tube: [[0, 1.55, -0.01], [0, 1.585, -0.05], [0, 1.592, -0.154]], radius: 0.0018, material: "brass" }], turn: [i * 120, 0, 0] })),
    { tube: [[0, 1.33, 0], [0.05, 1.36, 0], [0.05, 1.5, 0], [0, 1.545, 0], [-0.05, 1.5, 0], [-0.05, 1.36, 0], [0, 1.33, 0]], radius: 0.0018, material: "brass" },
    { lathe: [[0.004, 1.54], [0.006, 1.56], [0.0105, 1.6], [0.008, 1.612], [0, 1.618]], material: "brass" },
    // The switch on a chain.
    each(16, i => ({ ball: 0.0021, at: [0.033, 1.33 - i * 0.0052, 0], material: "brass" })),
    { lathe: [[0.0035, 1.236], [0.0045, 1.24], [0.0025, 1.254]], at: [0.033, 0, 0], material: "brass" },
  ],
})
