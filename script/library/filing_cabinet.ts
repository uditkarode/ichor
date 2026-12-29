import { each, model } from "ichor"

const [w, h, d] = [0.46, 1.32, 0.62]
const paint = { of: "plastic", color: "#8a8d84", rough: 0.4 } as const
const drawers = 4
const high = (h - 0.07) / drawers
const front = -d / 2

export default model({
  size: [w, h, d],
  weight: 45,
  made_of: "metal",
  stands: "floor",
  handle: [0, 1.17, -0.33],
  words: "office cabinet, file drawers, archive cabinet, cabinet, drawer cabinet",
  parts: [
    { box: [w - 0.03, 0.04, d - 0.05], at: [0, 0, 0.01], material: { color: "#1c1d1c", rough: 0.6 } },
    { box: [w, h - 0.04, d - 0.022], round: 0.005, at: [0, 0.04, 0.011], material: paint },
    // Dark gaps around the drawers, and each drawer with a handle, a holder for a label and a catch.
    { box: [w - 0.026, h - 0.07, 0.004], at: [0, 0.055, front + 0.0215], material: { color: "#121312", rough: 0.8 } },
    each(drawers, i => ({
      at: [0, 0.055 + i * high, front + 0.012],
      parts: [
        { box: [w - 0.032, high - 0.007, 0.02], round: 0.004, at: [0, 0.0035, 0], material: paint },
        // The handle is a bent sheet that one puts the fingers behind.
        { tube: [[-0.055, high * 0.56, -0.008], [-0.055, high * 0.56, -0.032], [0.055, high * 0.56, -0.032], [0.055, high * 0.56, -0.008]], radius: 0.011, flat: 0.28, bend: 0.012, material: "steel" },
        {
          outline: [[-0.04, 0], [0.04, 0], [0.04, 0.034], [-0.04, 0.034]], holes: [[[-0.034, 0.006], [0.034, 0.006], [0.034, 0.028], [-0.034, 0.028]]],
          depth: 0.004, corners: 0.003, round: 0.001, at: [0, high * 0.72, -0.011], material: "steel",
        },
        { box: [0.07, 0.026, 0.001], at: [0, high * 0.72 + 0.004, -0.0105], material: { of: "paper", color: "#e9e4d2" } },
        { text: ["S-Z", "M-R", "G-L", "A-F"][i]!, height: 0.011, at: [0, high * 0.72 + 0.0115, -0.011], material: { color: "#23272b" } },
        { box: [0.016, 0.011, 0.008], round: 0.002, at: [-0.075, high * 0.56 - 0.0055, -0.012], grain: "x", material: "steel" },
      ],
    })),
    { lathe: [[0.0095, 0], [0.0095, 0.005], [0.0075, 0.007], [0, 0.007]], at: [-w / 2 + 0.04, h - 0.024, front + 0.001], turn: [0, -90, 0], material: "steel" },
  ],
})
