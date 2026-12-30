import { model } from "ichor"

export default model({
  size: [0.6, 0.78, 0.07],
  made_of: "metal",
  hinge: "right",
  parts: [
    { box: [0.6, 0.78, 0.05], round: 0.008, at: [0, 0, 0.01], material: { of: "steel", color: "#3c4146" } },
    { box: [0.16, 0.2, 0.012], round: 0.004, at: [-0.12, 0.46, -0.02], material: "#15171a" },
    { box: [0.12, 0.035, 0.004], at: [-0.12, 0.61, -0.028], material: { color: "#79e08c", glow: 12 } },
    { cylinder: [0.03, 0.05], at: [0.14, 0.4, -0.03], turn: [0, 90, 0], material: "brass" },
    { box: [0.03, 0.18, 0.02], round: 0.006, at: [0.14, 0.33, -0.05], material: "brass" },
  ],
})
