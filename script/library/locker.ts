import { each, model } from "ichor"

const [w, h, d] = [0.4, 1.8, 0.5]
const paint = { of: "plastic", color: "#4c6a7d", rough: 0.38 } as const
const front = -d / 2

export default model({
  size: [w, h, d],
  weight: 35,
  made_of: "metal",
  stands: "floor",
  handle: [-0.145, 0.96, -0.278],
  words: "metal locker, school locker, tall locker",
  parts: [
    each([-1, 1], x => each([-1, 1], z => ({ box: [0.03, 0.1, 0.03], at: [x * (w / 2 - 0.02), 0, z * (d / 2 - 0.03)], material: paint }))),
    { box: [w, h - 0.08, d - 0.012], round: 0.003, at: [0, 0.08, 0.006], material: paint },
    { box: [w - 0.024, h - 0.114, 0.003], at: [0, 0.097, front + 0.011], material: { color: "#0d1216", rough: 0.8 } },
    // The door has slits at the top and at the bottom.
    {
      outline: [[-w / 2 + 0.015, 0.1], [w / 2 - 0.015, 0.1], [w / 2 - 0.015, h - 0.02], [-w / 2 + 0.015, h - 0.02]],
      holes: [0.2, 0.225, 0.25, 0.275, 0.3, 1.6, 1.625, 1.65, 1.675, 1.7].map(y => [[-0.1, y], [0.1, y], [0.1, y + 0.008], [-0.1, y + 0.008]] as const),
      depth: 0.018, round: 0.003, corners: 0.003, at: [0, 0, front + 0.004], material: paint,
    },
    each([0.2, 0.225, 0.25, 0.275, 0.3, 1.6, 1.625, 1.65, 1.675, 1.7], y => ({ box: [0.2, 0.013, 0.0015], at: [0, y + 0.007, front - 0.004], turn: [0, -38, 0], material: paint })),
    each([0.3, 0.95, 1.6], y => ({ cylinder: [0.006, 0.07], round: 0.001, at: [w / 2 - 0.012, y - 0.035, front - 0.004], material: "steel" })),
    // A handle with a loop for a padlock, and the number.
    { box: [0.045, 0.14, 0.004], round: 0.0015, at: [-w / 2 + 0.055, 0.9, front - 0.006], material: "steel" },
    { tube: [[-w / 2 + 0.055, 0.925, front - 0.006], [-w / 2 + 0.055, 0.925, front - 0.028], [-w / 2 + 0.055, 1.0, front - 0.028], [-w / 2 + 0.055, 1.0, front - 0.006]], radius: 0.007, flat: 0.5, bend: 0.01, material: "steel" },
    { ring: [0.009, 0.0022], at: [-w / 2 + 0.055, 0.914, front - 0.015], turn: [0, 90, 90], material: "steel" },
    { box: [0.055, 0.026, 0.002], round: 0.0008, at: [0, 1.5, front - 0.006], grain: "x", material: "steel" },
    { text: "17", height: 0.014, at: [0, 1.506, front - 0.007], material: { color: "#101418" } },
  ],
})
