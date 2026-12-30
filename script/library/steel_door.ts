import { each, model } from "ichor"

const [w, h, d] = [0.95, 2.1, 0.05]
const paint = { of: "plastic", color: "#5e6b6e", rough: 0.42 } as const
const dark = { color: "#0c0d0e", rough: 0.6 } as const

export default model({
  size: [w, h, d],
  hinge: "left",
  weight: 60,
  made_of: "metal",
  stands: "floor",
  handle: [-0.33, 1.1, -0.081],
  words: "metal door, security door, fire door, industrial door, cell door, iron door",
  parts: [
    // A hollow door of sheet metal with a narrow window.
    {
      outline: [[-w / 2, 0], [w / 2, 0], [w / 2, h], [-w / 2, h]], holes: [[[-0.29, 1.3], [-0.13, 1.3], [-0.13, 1.86], [-0.29, 1.86]]],
      depth: d, round: 0.003, corners: 0.004, material: paint,
    },
    { box: [0.18, 0.58, 0.006], round: 0.0005, at: [-0.21, 1.29, 0], material: "glass" },
    // Wires in the glass.
    each(5, i => ({ box: [0.0008, 0.56, 0.0008], at: [-0.21 + (i - 2) * 0.03, 1.3, 0], material: "iron" })),
    each(18, i => ({ box: [0.16, 0.0008, 0.0008], at: [-0.21, 1.315 + i * 0.031, 0], material: "iron" })),
    each([-1, 1], s => [
      {
        outline: [[-0.32, 1.27], [-0.1, 1.27], [-0.1, 1.89], [-0.32, 1.89]], holes: [[[-0.293, 1.297], [-0.127, 1.297], [-0.127, 1.863], [-0.293, 1.863]]],
        depth: 0.008, corners: 0.006, round: 0.0025, at: [0, 0, s * (d / 2 + 0.002)], material: paint,
      },
      each([-0.31, -0.11], x => each([1.29, 1.48, 1.68, 1.87], y => ({ ball: [0.009, 0.009, 0.005], at: [x, y - 0.0045, s * (d / 2 + 0.006)], material: "steel" }))),
      // A plate at the bottom for feet, and one at the handle for hands.
      { box: [w - 0.06, 0.24, 0.0025], round: 0.001, at: [0, 0.03, s * (d / 2 + 0.001)], material: { color: "#b9b8b3", rough: 0.32, metal: true } },
      each([-1, 0, 1], x => each([0.055, 0.245], y => ({ ball: [0.008, 0.008, 0.004], at: [x * 0.42, y - 0.004, s * (d / 2 + 0.0025)], material: "steel" }))),
      { box: [0.09, 0.3, 0.003], round: 0.0012, at: [-0.395, 0.9, s * (d / 2 + 0.0012)], material: "steel" },
      { lathe: [[0.024, 0], [0.024, 0.005], [0.02, 0.009], [0.011, 0.01], [0.011, 0.045]], at: [-0.395, 1.1, s * (d / 2 + 0.002)], turn: [0, s * 90, 0], material: "steel" },
      { tube: [[-0.395, 1.1, s * (d / 2 + 0.042)], [-0.395, 1.1, s * (d / 2 + 0.056)], [-0.26, 1.1, s * (d / 2 + 0.056)], [-0.26, 1.1, s * (d / 2 + 0.03)]], radius: 0.0095, bend: 0.014, material: "steel" },
      { lathe: [[0.017, 0], [0.017, 0.004], [0.014, 0.007], [0, 0.008]], at: [-0.395, 0.96, s * (d / 2 + 0.002)], turn: [0, s * 90, 0], material: "steel" },
      { box: [0.0025, 0.012, 0.001], at: [-0.395, 0.954, s * (d / 2 + 0.0102)], material: dark },
    ]),
    // The arm at the top that closes it.
    { box: [0.26, 0.06, 0.042], round: 0.006, at: [0.24, 1.98, -d / 2 - 0.021], material: { of: "plastic", color: "#34383a", rough: 0.35 } },
    { cylinder: [0.012, 0.014], at: [0.17, 2.04, -d / 2 - 0.022], material: "steel" },
    { tube: [[0.17, 2.05, -d / 2 - 0.022], [-0.06, 2.05, -d / 2 - 0.05]], radius: 0.01, flat: 0.35, material: "steel" },
    each([0.25, 1.05, 1.85], y => ({ cylinder: [0.009, 0.11], round: 0.002, at: [w / 2, y - 0.055, -d / 2 - 0.004], material: "steel" })),
  ],
})
