import { each, model } from "ichor"

export default model({
  size: [3, 1.1, 0.08],
  parts: [
    each([0.25, 0.8], y => ({ box: [3, 0.07, 0.025], at: [0, y, 0.02], material: "oak" })),
    each(20, i => ({ box: [0.09, 1.1, 0.02], round: 0.004, at: [-1.425 + i * 0.15, 0, -0.01], material: "oak" })),
  ],
})
