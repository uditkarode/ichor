import { model } from "ichor"

export default model({
  size: [0.22, 0.035, 0.3],
  parts: [
    { box: [0.22, 0.004, 0.3], round: 0.001, material: { of: "leather", color: "#6d1f1a" } },
    { box: [0.21, 0.027, 0.285], at: [0.003, 0.004, 0], material: "paper" },
    { box: [0.22, 0.004, 0.3], round: 0.001, at: [0, 0.031, 0], material: { of: "leather", color: "#6d1f1a" } },
    { box: [0.004, 0.035, 0.3], at: [-0.108, 0, 0], material: { of: "leather", color: "#6d1f1a" } },
  ],
})
