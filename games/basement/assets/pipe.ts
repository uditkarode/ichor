import { model } from "ichor"

export default model({
  size: [4.6, 0.3, 0.12],
  made_of: "metal",
  parts: [
    { cylinder: [0.05, 4.6], at: [-2.3, 0.12, 0], turn: [0, 0, 90], material: { color: "#6a4a36", metal: true, rough: 0.7 } },
    { box: [0.03, 0.2, 0.12], at: [-1.6, 0.1, 0], material: "iron" },
    { box: [0.03, 0.2, 0.12], at: [1.6, 0.1, 0], material: "iron" },
  ],
})
