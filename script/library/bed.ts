import { each, model } from "ichor"

const [w, h, d] = [0.98, 0.95, 2.08]
const wood = "pine"

export default model({
  size: [w, h, d],
  top: 0.55,
  weight: 55,
  made_of: "fabric",
  stands: "floor",
  seat: [0, 0.55, -0.3],
  words: "single bed, wooden bed, bunk",
  parts: [
    // The head is at the back, and the lower foot of the bed at the front.
    each([-1, 1], x => [
      { box: [0.06, 0.9, 0.06], round: 0.008, at: [x * (w / 2 - 0.03), 0, d / 2 - 0.03], material: wood },
      { box: [0.06, 0.5, 0.06], round: 0.008, at: [x * (w / 2 - 0.03), 0, -d / 2 + 0.03], material: wood },
      { lathe: [[0.022, 0], [0.012, 0.006], [0.012, 0.01], [0.028, 0.03], [0.02, 0.048], [0, 0.052]], at: [x * (w / 2 - 0.03), 0.898, d / 2 - 0.03], material: wood },
      { box: [0.026, 0.16, d - 0.11], round: 0.004, at: [x * (w / 2 - 0.028), 0.22, 0], grain: "z", material: wood },
    ]),
    { box: [w - 0.12, 0.085, 0.03], round: 0.01, at: [0, 0.79, d / 2 - 0.03], grain: "x", material: wood },
    { box: [w - 0.12, 0.07, 0.026], round: 0.006, at: [0, 0.5, d / 2 - 0.03], grain: "x", material: wood },
    each(7, i => ({ box: [0.05, 0.25, 0.014], round: 0.003, at: [(i - 3) * 0.118, 0.555, d / 2 - 0.03], material: wood })),
    { box: [w - 0.12, 0.26, 0.026], round: 0.008, at: [0, 0.2, -d / 2 + 0.03], grain: "x", material: wood },
    { box: [w - 0.09, 0.17, d - 0.1], round: 0.045, swell: 0.008, at: [0, 0.27, 0], material: { of: "cloth", color: "#d9d4c6" } },
    // A blanket that hangs over the sides, a sheet that is folded back over it, and a pillow.
    { box: [w + 0.004, 0.21, 1.34], round: 0.03, swell: 0.01, at: [0, 0.262, -0.305], material: { of: "cloth", color: "#3c5068" } },
    { box: [w + 0.012, 0.212, 0.25], round: 0.032, swell: 0.004, at: [0, 0.266, 0.3], material: { of: "cloth", color: "#e6e1d4" } },
    { box: [0.62, 0.1, 0.36], round: 0.048, swell: 0.035, at: [0.01, 0.462, 0.77], turn: [2, 9, 0], material: { of: "cloth", color: "#ece8dd" } },
  ],
})
