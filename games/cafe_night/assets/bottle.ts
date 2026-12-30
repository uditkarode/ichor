import { model } from "ichor"

export default model({
  size: [0.076, 0.3, 0.076],
  hold: { grip: "around", at: [0, 0.1, 0], thumb: "top" },
  vessel: true,
  parts: [
    { cylinder: [0.038, 0.19], material: { of: "glass", color: "#274a2a" } },
    { cylinder: [0.026, 0.04], at: [0, 0.19, 0], material: { of: "glass", color: "#274a2a" } },
    { cylinder: [0.014, 0.07], at: [0, 0.23, 0], material: { of: "glass", color: "#274a2a" } },
  ],
})
