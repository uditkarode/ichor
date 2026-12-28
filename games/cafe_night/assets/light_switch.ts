import { model } from "ichor"

/** The small lamp in it shows where it is in the dark. */
export default model({
  size: [0.09, 0.13, 0.02],
  parts: [
    { box: [0.09, 0.13, 0.008], round: 0.003, at: [0, 0, 0.006], material: { of: "plastic", color: "#e9e4d6" } },
    { box: [0.045, 0.075, 0.01], round: 0.002, at: [0, 0.028, -0.003], material: { of: "plastic", color: "#d8d2c2" } },
    { box: [0.012, 0.006, 0.002], at: [0, 0.092, -0.008], material: { color: "#ff9a4a", glow: 60 } },
  ],
})
