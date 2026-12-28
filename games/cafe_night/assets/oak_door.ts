import { model } from "ichor"
export default model({
  size: [0.9, 2.05, 0.05],
  hinge: "left",
  parts: [
    { box: [0.9, 2.05, 0.045], material: "oak" },
    { ball: 0.03, at: [-0.38, 1.0, -0.05], material: "brass" },
    { ball: 0.03, at: [-0.38, 1.0, 0.05], material: "brass" },
  ],
})
