import { each, model } from "ichor"

const zinc = { color: "#8e9396", rough: 0.42, metal: true } as const
const r = (y: number) => 0.21 + y * 0.062

export default model({
  size: [0.56, 0.72, 0.52],
  hold: { grip: "two_hands", at: [0, 0.49, 0] },
  weight: 5,
  made_of: "metal",
  stands: "floor",
  words: "bin, metal bin, garbage can, rubbish bin, dustbin, waste bin",
  parts: [
    // Sheet metal with ribs, hoops, and a rim.
    { lathe: [[0.2, 0], [0.207, 0.004], [r(0.02), 0.02], [r(0.63), 0.63], [0.243, 0.6305]], round: 0.0015, material: zinc },
    each(30, i => ({ parts: [{ tube: [[0, 0.09, -r(0.09) + 0.001], [0, 0.1, -r(0.1) - 0.0035], [0, 0.55, -r(0.55) - 0.0035], [0, 0.56, -r(0.56) + 0.001]], radius: 0.006, flat: 0.7, material: zinc }], turn: [i * 12, 0, 0] })),
    each([0.045, 0.598], y => ({ ring: [r(y), 0.0055], at: [0, y - 0.0055, 0], material: zinc })),
    // The lid with its steps and a handle, and handles at the sides.
    { lathe: [[0.254, 0.605], [0.2565, 0.606], [0.2575, 0.632], [0.252, 0.64], [0.22, 0.647], [0.212, 0.655], [0.15, 0.671], [0.142, 0.678], [0.06, 0.688], [0, 0.69]], round: 0.0015, material: zinc },
    { tube: [[-0.062, 0.683, 0], [-0.056, 0.71, 0], [-0.03, 0.7145, 0], [0.03, 0.7145, 0], [0.056, 0.71, 0], [0.062, 0.683, 0]], radius: 0.0055, material: "steel" },
    each([-1, 1], x => [
      { box: [0.006, 0.05, 0.1], round: 0.002, at: [x * 0.2445, 0.48, 0], turn: [0, 0, x * -3.5], material: zinc },
      { tube: [[x * 0.246, 0.515, -0.036], [x * 0.263, 0.51, -0.036], [x * 0.274, 0.488, -0.03], [x * 0.274, 0.488, 0.03], [x * 0.263, 0.51, 0.036], [x * 0.246, 0.515, 0.036]], radius: 0.0048, material: "steel" },
      each([-1, 1], z => ({ ball: [0.006, 0.01, 0.01], at: [x * 0.2475, 0.49, z * 0.043], material: "steel" })),
    ]),
  ],
})
