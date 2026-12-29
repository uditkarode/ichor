import { each, model } from "ichor"

const black = { of: "plastic", color: "#17181a", rough: 0.45 } as const
const cloth = { of: "cloth", color: "#2b3036" } as const

export default model({
  size: [0.64, 1.08, 0.64],
  top: 0.5,
  hold: { grip: "two_hands", at: [0, 0.68, -0.01] },
  weight: 13,
  made_of: "plastic",
  stands: "floor",
  seat: [0, 0.5, 0],
  words: "swivel chair, desk chair, computer chair",
  parts: [
    // Five arms with wheels.
    each(5, i => ({
      turn: [i * 72 + 36, 0, 0],
      parts: [
        { tube: [[0, 0.1, -0.03], [0, 0.1, -0.16], [0, 0.073, -0.285]], radius: [0.026, 0.022, 0.015], flat: 0.75, material: black },
        { cylinder: [0.0055, 0.03], at: [0, 0.055, -0.28], material: "steel" },
        {
          at: [0, 0, -0.28], turn: [i * 47, 0, 0],
          parts: [
            each([-1, 1], s => ({ lathe: [[0.022, 0], [0.026, 0.002], [0.026, 0.013], [0.022, 0.015]], round: 0.003, at: [s > 0 ? 0.0055 : -0.0205, 0.026, 0.012], turn: [0, 0, -90], material: { of: "rubber", color: "#26272a", rough: 0.5 } })),
            { tube: [[0, 0.03, 0.034], [0, 0.056, 0.022], [0, 0.058, -0.006], [0, 0.04, -0.02]], radius: 0.021, flat: 0.16, material: black },
          ],
        },
      ],
    })),
    { lathe: [[0.045, 0.075], [0.048, 0.09], [0.042, 0.125], [0.03, 0.135]], material: black },
    // The column, in three pieces that slide into each other.
    { cylinder: [0.026, 0.15], at: [0, 0.12, 0], material: black },
    { cylinder: [0.0145, 0.2], at: [0, 0.22, 0], material: "steel" },
    { box: [0.17, 0.035, 0.24], round: 0.01, at: [0, 0.405, 0.02], material: black },
    { tube: [[-0.07, 0.418, -0.02], [-0.2, 0.415, -0.03], [-0.25, 0.41, -0.03]], radius: [0.004, 0.004, 0.009], material: black },
    // The seat: a shell with a cushion.
    { box: [0.47, 0.022, 0.45], round: 0.011, at: [0, 0.435, -0.01], material: black },
    { box: [0.49, 0.055, 0.47], round: 0.026, swell: 0.012, at: [0, 0.448, -0.01], material: cloth },
    // The back on its bent bar.
    { tube: [[0, 0.415, 0.08], [0, 0.415, 0.27], [0, 0.55, 0.285], [0, 0.78, 0.26]], radius: 0.032, flat: 0.3, bend: 0.06, material: black },
    { box: [0.41, 0.5, 0.02], round: 0.01, at: [0, 0.575, 0.24], turn: [0, 6, 0], material: black },
    { box: [0.43, 0.52, 0.05], round: 0.024, swell: 0.014, at: [0, 0.565, 0.206], turn: [0, 6, 0], material: cloth },
    // Arms.
    each([-1, 1], s => [
      { tube: [[s * 0.1, 0.424, 0.03], [s * 0.27, 0.424, 0.03], [s * 0.275, 0.62, 0.03], [s * 0.275, 0.68, 0.0]], radius: 0.024, flat: 0.35, bend: 0.05, material: black },
      { box: [0.07, 0.026, 0.25], round: 0.012, at: [s * 0.275, 0.675, -0.01], material: { of: "rubber", color: "#1c1d1f", rough: 0.55 } },
    ]),
  ],
})
