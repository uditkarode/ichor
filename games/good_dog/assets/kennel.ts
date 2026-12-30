import { each, model } from "ichor"

export default model({
  size: [0.9, 0.95, 1.1],
  made_of: "wood",
  parts: [
    { box: [0.8, 0.05, 1.0], material: "oak" },
    each([-0.385, 0.385], x => ({ box: [0.03, 0.6, 1.0], at: [x, 0.05, 0], material: "oak" })),
    { box: [0.8, 0.6, 0.03], at: [0, 0.05, 0.485], material: "oak" },
    { outline: [[-0.4, 0], [-0.2, 0], [-0.2, 0.42], [0.2, 0.42], [0.2, 0], [0.4, 0], [0.4, 0.6], [0, 0.88], [-0.4, 0.6]], depth: 0.03, at: [0, 0.05, -0.485], material: "oak" },
    each([-1, 1], side => ({ box: [0.56, 0.03, 1.1], at: [side * 0.21, 0.74, 0], turn: [0, 0, side * -35], material: "#7a2f22" })),
  ],
})
