import { each, model } from "ichor"

const [w, h, d] = [0.36, 0.2, 0.05]
const white = { color: "#eaf6ee", rough: 0.4, glow: 900 } as const

export default model({
  size: [w, h, d],
  weight: 1.2,
  made_of: "plastic",
  stands: "wall",
  words: "emergency exit sign, exit light, green sign",
  parts: [
    { box: [w, h, 0.034], round: 0.006, at: [0, 0, d / 2 - 0.017], material: { of: "plastic", color: "#cfd1cf", rough: 0.4 } },
    { box: [w - 0.022, h - 0.022, 0.012], round: 0.003, at: [0, 0.011, -d / 2 + 0.013], material: { color: "#0c7a3c", rough: 0.3, glow: 260 } },
    // A man who runs to a door, and the word.
    { parts: [
      { outline: [[-0.026, 0], [0.026, 0], [0.026, 0.092], [-0.026, 0.092]], depth: 0.001, at: [-0.066, 0.0, 0], material: white },
      { ball: [0.0155, 0.0155, 0.002], at: [-0.005, 0.0705, 0], material: white },
      { tube: [[-0.0005, 0.064, 0], [0.0065, 0.036, 0]], radius: 0.0075, flat: 0.12, material: white },
      { tube: [[0.006, 0.037, 0], [-0.01, 0.025, 0], [-0.0165, 0.004, 0]], radius: 0.0052, flat: 0.16, bend: 0.004, material: white },
      { tube: [[0.007, 0.037, 0], [0.014, 0.019, 0], [0.033, 0.018, 0]], radius: 0.0052, flat: 0.16, bend: 0.004, material: white },
      { tube: [[0.001, 0.06, 0], [-0.017, 0.052, 0], [-0.026, 0.062, 0]], radius: 0.004, flat: 0.2, bend: 0.004, material: white },
      { tube: [[0.002, 0.061, 0], [0.018, 0.055, 0], [0.0215, 0.041, 0]], radius: 0.004, flat: 0.2, bend: 0.004, material: white },
    ], at: [-0.052, 0.053, -d / 2 + 0.0068] },
    { text: "EXIT", height: 0.056, at: [0.074, 0.071, -d / 2 + 0.0072], material: white },
    each([-1, 1], x => ({ cylinder: [0.004, 0.012], at: [x * 0.12, h - 0.004, d / 2 - 0.017], material: "steel" })),
  ],
})
