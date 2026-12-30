import { each, model } from "ichor"

const iron = { of: "iron", color: "#26322d", rough: 0.42 } as const

export default model({
  size: [0.52, 3.6, 0.4],
  weight: 120,
  made_of: "metal",
  stands: "floor",
  words: "lamppost, lamp post, park lamp, victorian street lamp, outdoor lamp",
  parts: [
    // A foot with steps, a post with flutes and collars, and arms for a ladder.
    { lathe: [[0.19, 0], [0.2, 0.01], [0.2, 0.07], [0.175, 0.1], [0.15, 0.12], [0.145, 0.42], [0.155, 0.44], [0.15, 0.47], [0.1, 0.52], [0.075, 0.62], [0.085, 0.65], [0.085, 0.68], [0.062, 0.71], [0.05, 0.9], [0.042, 2.3], [0.055, 2.32], [0.055, 2.36], [0.04, 2.39], [0.036, 2.62], [0.05, 2.65], [0.075, 2.74], [0.1, 2.77], [0.1, 2.79], [0, 2.79]], round: 0.003, material: iron },
    each(12, i => ({ parts: [{ tube: [[0, 0.15, -0.145], [0, 0.16, -0.149], [0, 0.4, -0.1465], [0, 0.41, -0.143]], radius: 0.011, flat: 0.6, material: iron }, { tube: [[0, 0.76, -0.056], [0, 0.95, -0.0495], [0, 2.26, -0.0425], [0, 2.29, -0.04]], radius: 0.0055, material: iron }], turn: [i * 30, 0, 0] })),
    { tube: [[-0.24, 2.5, 0], [0.24, 2.5, 0]], radius: 0.0125, material: iron },
    each([-1, 1], x => ({ ball: 0.02, at: [x * 0.24, 2.48, 0], material: iron })),
    // The lantern: glass between four bars that lean out, a lamp, and a roof.
    each(4, i => ({ parts: [
      { tube: [[-0.098, 2.79, -0.098], [-0.158, 3.24, -0.158]], radius: 0.0095, material: iron },
      { tube: [[-0.1, 2.795, -0.1], [0.1, 2.795, -0.1]], radius: 0.0095, material: iron },
      { tube: [[-0.158, 3.24, -0.158], [0.158, 3.24, -0.158]], radius: 0.0105, material: iron },
      { parts: [{ outline: [[-0.092, 0], [0.092, 0], [0.151, 0.446], [-0.151, 0.446]], depth: 0.003, round: 0.0004, material: "glass" }], at: [0, 2.795, -0.1], turn: [0, -7.6, 0] },
      { outline: [[-0.182, 0], [0.182, 0], [0.055, 0.19], [-0.055, 0.19]], depth: 0.007, round: 0.0015, corners: 0.003, at: [0, 3.245, -0.18], turn: [0, 42, 0], material: iron },
      { ball: [0.03, 0.045, 0.03], at: [-0.17, 3.24, -0.17], material: iron },
    ], turn: [i * 90, 0, 0] })),
    { box: [0.35, 0.012, 0.35], round: 0.004, at: [0, 3.238, 0], material: iron },
    { lathe: [[0.075, 3.37], [0.082, 3.385], [0.06, 3.42], [0.035, 3.45], [0.03, 3.48], [0.04, 3.495], [0.022, 3.515], [0.012, 3.55], [0, 3.6]], round: 0.002, material: iron },
    { cylinder: [0.02, 0.09], at: [0, 2.79, 0], material: "brass" },
    { lathe: [[0.018, 2.88], [0.036, 2.92], [0.045, 2.98], [0.036, 3.04], [0.018, 3.075], [0, 3.082]], material: { color: "#ffdca0", glow: 30000 } },
  ],
})
