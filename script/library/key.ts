import { model } from "ichor"

export default model({
  size: [0.03, 0.007, 0.082],
  hold: { grip: "flat", at: [0, 0.0035, 0.025], thumb: "left", palm: "bottom" },
  weight: 0.04,
  made_of: "metal",
  stands: "floor",
  body: "thin",
  words: "old key, door key, skeleton key, brass key, rusty key",
  parts: [
    // A bow of three rings, a shaft with collars, and the bit with its cuts.
    { parts: [
      { tube: [[0, 0.0585, 0], [0.0085, 0.0625, 0], [0.0115, 0.071, 0], [0.0075, 0.0785, 0], [0, 0.0805, 0], [-0.0075, 0.0785, 0], [-0.0115, 0.071, 0], [-0.0085, 0.0625, 0], [0, 0.0585, 0]], radius: 0.0017, material: "brass" },
      { lathe: [[0.0008, 0], [0.0024, 0.0006], [0.0024, 0.047], [0.0036, 0.0476], [0.0036, 0.0496], [0.0026, 0.0502], [0.0026, 0.0526], [0.0036, 0.0532], [0.0036, 0.0552], [0.0022, 0.0575], [0.0012, 0.06]], round: 0.0003, material: "brass" },
      { outline: [[0.0015, 0.003], [0.0145, 0.003], [0.0145, 0.0075], [0.0095, 0.0075], [0.0095, 0.0095], [0.0145, 0.0095], [0.0145, 0.0165], [0.0115, 0.0165], [0.0115, 0.0145], [0.007, 0.0145], [0.007, 0.0175], [0.0015, 0.0175]], depth: 0.0024, round: 0.0003, material: "brass" },
      { ring: [0.0029, 0.0004], at: [0, 0.0445, 0], material: "brass" },
    ], at: [-0.0015, 0.0036, -0.041], turn: [0, 90, 0] },
  ],
})
