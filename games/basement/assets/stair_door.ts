import { model } from "ichor"

export default model({
  size: [0.9, 2.05, 0.06],
  made_of: "metal",
  handle: [-0.28, 1.04, -0.05],
  hinge: "left",
  parts: [
    { box: [0.9, 2.05, 0.05], material: { color: "#6b2a22", metal: true, rough: 0.6 } },
    { box: [0.7, 0.25, 0.06], at: [0, 0.12, 0], material: "steel" },
    { box: [0.7, 0.08, 0.1], at: [0, 1.0, 0], material: "steel" },
  ],
})
