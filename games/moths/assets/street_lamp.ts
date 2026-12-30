import { model } from "ichor"

export default model({
  size: [0.24, 2.36, 0.24],
  made_of: "metal",
  parts: [
    { cylinder: [0.12, 0.06], material: "iron" },
    { cylinder: [0.035, 2.02], at: [0, 0.06, 0], material: "iron" },
    { ball: 0.12, at: [0, 2.08, 0], material: { color: "#ffd9a0", glow: 9000 } },
    { cylinder: [0.12, 0.04], at: [0, 2.32, 0], material: "iron" },
  ],
})
