import { each, model } from "ichor"

const [w, h, d] = [0.44, 0.36, 0.11]
const shell = { of: "leather", color: "#1a1a1c", rough: 0.45 } as const
const alu = { color: "#a9abad", rough: 0.32, metal: true } as const

export default model({
  size: [w, h, d],
  hold: { grip: "handle", at: [0, 0.351, 0], thumb: "left" },
  weight: 3,
  made_of: "fabric",
  stands: "floor",
  words: "attache case, black briefcase, money case, document case",
  parts: [
    // Shells of black leather in frames of aluminium.
    each([-1, 1], z => [
      { box: [w - 0.004, 0.312, 0.049], round: 0.007, swell: 0.0015, at: [0, 0.002, z * 0.0295], material: shell },
      { outline: [[-w / 2, 0], [w / 2, 0], [w / 2, 0.316], [-w / 2, 0.316]], holes: [[[-w / 2 + 0.006, 0.006], [w / 2 - 0.006, 0.006], [w / 2 - 0.006, 0.31], [-w / 2 + 0.006, 0.31]]], depth: 0.0085, corners: 0.01, round: 0.0014, at: [0, 0, z * 0.0048], material: alu },
    ]),
    each([-1, 1], x => each([-1, 1], z => each([0.012, 0.304], y => ({ ball: [0.022, 0.022, 0.018], at: [x * (w / 2 - 0.0115), y - 0.011, z * 0.0455], material: alu })))),
    // Locks with wheels of numbers.
    each([-1, 1], x => ({ parts: [
      { box: [0.052, 0.0045, 0.036], round: 0.0015, material: alu },
      { box: [0.03, 0.005, 0.014], round: 0.0015, at: [x * -0.004, 0.0038, -0.007], grain: "x", material: "steel" },
      each(3, i => ({ cylinder: [0.0048, 0.005], round: 0.0008, at: [-0.0055 + i * 0.0075, 0.003, 0.009], turn: [0, 0, 90], material: "brass" })),
    ], at: [x * 0.13, 0.3155, 0] })),
    // The handle on its mounts.
    each([-1, 1], x => ({ box: [0.02, 0.014, 0.022], round: 0.003, at: [x * 0.062, 0.3155, 0], material: alu })),
    { tube: [[-0.062, 0.322, 0], [-0.06, 0.3465, 0], [-0.04, 0.351, 0], [0.04, 0.351, 0], [0.06, 0.3465, 0], [0.062, 0.322, 0]], radius: [0.006, 0.0075, 0.0092, 0.0092, 0.0075, 0.006], bend: 0.014, material: shell },
  ],
})
