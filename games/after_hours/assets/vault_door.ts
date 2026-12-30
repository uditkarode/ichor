import { each, model } from "ichor"

const steel = { of: "steel", color: "#8d959a", rough: 0.28 } as const
const dark = { of: "steel", color: "#2b2f33", rough: 0.35 } as const
const brass = { of: "brass", color: "#c99a45", rough: 0.25 } as const

/** A heavy door with a wheel and bolts on both sides. */
export default model({
  size: [1.18, 2.28, 0.16],
  handle: [-0.2, 1.14, -0.1],
  hinge: "left",
  parts: [
    { box: [1.18, 2.28, 0.1], round: 0.01, material: steel },
    each([-1, 1], side => ({
      at: [0, 0, side * 0.05],
      parts: [
        { box: [0.94, 2.02, 0.03], round: 0.012, at: [0, 0.13, 0], material: dark },
        { box: [0.86, 1.94, 0.034], round: 0.012, at: [0, 0.17, 0], material: steel },
        each([0.3, 0.72, 1.56, 1.98], y => each([-0.36, 0.36], x => ({ cylinder: [0.035, 0.02], round: 0.006, at: [x, y, side * 0.018], turn: [0, side * 90, 0], material: brass }))),
        { at: [0, 1.14, side * 0.045], turn: [0, 90, 0], parts: [
          { ring: [0.2, 0.016], material: brass },
          each(3, i => ({ box: [0.39, 0.016, 0.016], turn: [i * 60, 0, 0], at: [0, -0.008, 0], material: brass })),
        ] },
      ],
    })),
  ],
})
