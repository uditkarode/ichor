import { each, model } from "ichor"

const [w, h, d] = [1.6, 0.75, 0.85]

export default model({
  size: [w, h, d],
  weight: 35,
  made_of: "wood",
  stands: "floor",
  words: "dining table, kitchen table, wooden table, meeting table",
  parts: [
    // Five boards make the top, with a cross piece at both ends.
    each(5, i => ({ box: [w - 0.17, 0.034, d / 5 - 0.0008], round: 0.0022, at: [0, h - 0.034, (i - 2) * (d / 5)], grain: "x", material: "oak" })),
    each([-1, 1], x => ({ box: [0.084, 0.034, d], round: 0.003, at: [x * (w / 2 - 0.042), h - 0.034, 0], grain: "z", material: "oak" })),
    // Rails, and legs that get thinner to the floor.
    each([-1, 1], z => ({ box: [w - 0.26, 0.09, 0.022], round: 0.002, at: [0, h - 0.124, z * (d / 2 - 0.085)], grain: "x", material: "oak" })),
    each([-1, 1], x => ({ box: [0.022, 0.09, d - 0.24], round: 0.002, at: [x * (w / 2 - 0.115), h - 0.124, 0], grain: "z", material: "oak" })),
    each([-1, 1], x => each([-1, 1], z => ({
      at: [x * (w / 2 - 0.1), 0, z * (d / 2 - 0.075)],
      parts: [
        { box: [0.074, 0.15, 0.074], round: 0.003, at: [0, h - 0.184, 0], material: "oak" },
        { lathe: [[0.019, 0], [0.022, 0.012], [0.021, 0.05], [0.034, 0.46], [0.0345, 0.5], [0.027, 0.51], [0.027, 0.518], [0.036, 0.53], [0.036, 0.545], [0.029, 0.556], [0.029, 0.568]], material: "oak" },
      ],
    }))),
  ],
})
