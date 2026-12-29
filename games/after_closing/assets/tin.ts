import { model } from "ichor"

export default model({
  size: [0.13, 0.13, 0.13],
  hold: { grip: "around", thumb: "top" },
  parts: [
    { cylinder: [0.062, 0.11], round: 0.004, material: { of: "steel", color: "#c23b2e", rough: 0.35 } },
    { cylinder: [0.065, 0.02], round: 0.004, at: [0, 0.11, 0], material: { of: "steel", color: "#d8d4c8", rough: 0.3 } },
  ],
})
