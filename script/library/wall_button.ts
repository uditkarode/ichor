import { each, model } from "ichor"

const [w, d] = [0.1, 0.062]

export default model({
  size: [w, w, d],
  weight: 0.2,
  made_of: "plastic",
  stands: "wall",
  handle: [0, 0.05, -0.031],
  words: "button, push button, red button, emergency button, emergency stop, alarm button",
  parts: [
    { box: [w, w, 0.03], round: 0.005, at: [0, 0, d / 2 - 0.015], material: { of: "plastic", color: "#c99a1c", rough: 0.42 } },
    each([-1, 1], x => each([-1, 1], y => ({ parts: [{ cylinder: [0.004, 0.001], round: 0.0004, material: "steel" }, { box: [0.0055, 0.0004, 0.001], at: [0, 0.0009, 0], turn: [35 * x + 20 * y, 0, 0], material: { color: "#141414" } }], at: [x * 0.04, w / 2 + y * 0.04, d / 2 - 0.03], turn: [0, -90, 0] }))),
    // The button on its collar, with arrows on it.
    { parts: [
      { lathe: [[0.0375, 0], [0.0375, 0.0006], [0, 0.0006]], round: 0.0002, material: { color: "#1b1c1e", rough: 0.6 } },
      { lathe: [[0.022, 0], [0.022, 0.006], [0.0195, 0.007], [0.0195, 0.001]], round: 0.0008, material: "steel" },
      { lathe: [[0.016, 0], [0.016, 0.012], [0.027, 0.0135], [0.0285, 0.017], [0.0282, 0.024], [0.0235, 0.0292], [0.012, 0.031], [0, 0.0314]], round: 0.0012, material: { of: "plastic", color: "#b01c14", rough: 0.28 } },
    ], at: [0, w / 2, d / 2 - 0.03], turn: [0, -90, 0] },
  ],
})
