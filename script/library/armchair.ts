import { each, model } from "ichor"

const leather = { of: "leather", color: "#5a2f1c", rough: 0.42 } as const
const [w, h, d] = [0.86, 0.86, 0.86]

export default model({
  size: [w, h, d],
  top: 0.45,
  weight: 28,
  made_of: "fabric",
  stands: "floor",
  seat: [0, 0.45, -0.04],
  words: "leather armchair, club chair, brown leather chair",
  parts: [
    each([-1, 1], x => each([-1, 1], z => ({ lathe: [[0.018, 0], [0.024, 0.02], [0.026, 0.085]], at: [x * (w / 2 - 0.09), 0, z * (d / 2 - 0.1)], material: "walnut" }))),
    { box: [w - 0.1, 0.2, d - 0.08], round: 0.03, at: [0, 0.08, 0.01], material: leather },
    // Arms with round fronts, and the back.
    each([-1, 1], x => [
      { box: [0.17, 0.42, d - 0.1], round: 0.035, swell: 0.008, at: [x * (w / 2 - 0.09), 0.08, 0], material: leather },
      { tube: [[x * (w / 2 - 0.095), 0.52, -d / 2 + 0.035], [x * (w / 2 - 0.095), 0.525, 0.1], [x * (w / 2 - 0.095), 0.56, d / 2 - 0.1]], radius: [0.088, 0.09, 0.08], material: leather },
      // Nails with round heads around the front of each arm.
      each(17, i => {
        const a = ((i - 8) / 8) * 2.35
        return { ball: [0.011, 0.011, 0.006], at: [x * (w / 2 - 0.095) + Math.sin(a) * 0.079, 0.5145 + Math.cos(a) * 0.079, -d / 2 + 0.0325], material: "brass" }
      }),
    ]),
    { box: [w - 0.24, 0.62, 0.2], round: 0.07, swell: 0.02, at: [0, 0.2, d / 2 - 0.16], turn: [0, 9, 0], material: leather },
    { tube: [[-w / 2 + 0.14, 0.79, d / 2 - 0.055], [w / 2 - 0.14, 0.79, d / 2 - 0.055]], radius: 0.068, material: leather },
    // Buttons that pull the leather in.
    each([[-0.16, 0.62], [0, 0.62], [0.16, 0.62], [-0.08, 0.74], [0.08, 0.74]], ([x, y]) => ({ ball: [0.022, 0.022, 0.01], at: [x, y - 0.011, d / 2 - 0.256 + (y - 0.2) * 0.158 - (0.02 - Math.abs(x) * 0.05)], material: leather })),
    { box: [w - 0.33, 0.15, 0.62], round: 0.05, swell: 0.028, at: [0, 0.275, -0.08], material: leather },
    { tube: [[-w / 2 + 0.19, 0.36, -0.385], [w / 2 - 0.19, 0.36, -0.385]], radius: 0.005, material: leather },
  ],
})
