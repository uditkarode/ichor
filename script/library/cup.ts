import { model } from "ichor"

const glaze = { color: "#c9c4b6", rough: 0.16 } as const

export default model({
  size: [0.118, 0.096, 0.084],
  hold: { grip: "around", at: [-0.017, 0.045, 0], thumb: "top", thick: 0.084 },
  rim: 0.08,
  weight: 0.35,
  made_of: "ceramic",
  stands: "floor",
  words: "mug, coffee cup, coffee mug, tea cup, cup of coffee, coffee",
  parts: [
    // The mug with an unglazed foot, its handle on the left, and coffee in it.
    { lathe: [[0.028, 0], [0.0305, 0.0006], [0.031, 0.003], [0, 0.003]], at: [-0.017, 0, 0], round: 0.0004, material: { color: "#a08a6c", rough: 0.8 } },
    { lathe: [[0.0325, 0.0022], [0.039, 0.008], [0.0415, 0.018], [0.0418, 0.06], [0.0412, 0.09], [0.0418, 0.0945], [0.0405, 0.096], [0.0385, 0.0945], [0.038, 0.06], [0.0375, 0.018], [0.031, 0.008], [0, 0.007]], round: 0.0006, at: [-0.017, 0, 0], material: glaze },
    { lathe: [[0.0375, 0.0794], [0.0372, 0.08], [0, 0.0802]], round: 0.0002, at: [-0.017, 0, 0], material: { color: "#1c0d05", rough: 0.07 } },
    { tube: [[0.0215, 0.077, 0], [0.036, 0.0795, 0], [0.0535, 0.069, 0], [0.055, 0.048, 0], [0.046, 0.0315, 0], [0.0225, 0.022, 0]], radius: [0.0072, 0.0056, 0.0052, 0.0052, 0.0056, 0.0072], flat: 0.72, material: glaze },
    { lathe: [[0.0421, 0.0628], [0.04225, 0.0632], [0.04225, 0.0688], [0.0421, 0.0692]], round: 0.0001, at: [-0.017, 0, 0], material: { color: "#7a2f22", rough: 0.18 } },
  ],
})
