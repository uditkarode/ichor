import { each, model } from "ichor"

const steel = { of: "steel", color: "#7d868c", rough: 0.35 } as const
const dark = { of: "steel", color: "#33383c", rough: 0.4 } as const

export default model({
  size: [0.88, 2.08, 0.07],
  handle: [-0.13, 1.4, -0.04],
  hinge: "left",
  parts: [
    { box: [0.88, 2.08, 0.06], round: 0.008, material: steel },
    each([0.25, 1.05, 1.85], y => each([-1, 1], side => ({ box: [0.7, 0.05, 0.01], round: 0.003, at: [0, y, side * 0.032], material: dark }))),
    each([-1, 1], side => ({ parts: [
      { ring: [0.13, 0.013], material: dark },
      each(3, i => ({ box: [0.25, 0.014, 0.014], turn: [i * 60, 0, 0], at: [0, 0, 0], material: dark })),
    ], at: [0, 1.4, side * 0.035], turn: [0, 90, 0] })),
  ],
})
