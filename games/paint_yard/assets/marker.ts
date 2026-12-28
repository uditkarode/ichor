import { model } from "ichor"

export default model({
  size: [0.09, 0.3, 0.56],
  words: "paint marker, paintball gun",
  parts: [
    // The barrel, with a blue ring at its end.
    { cylinder: [0.013, 0.27], at: [0, 0.165, -0.015], turn: [0, -90, 0], material: "steel" },
    { cylinder: [0.017, 0.035], at: [0, 0.165, -0.24], turn: [0, -90, 0], material: { color: "#2f8dff", rough: 0.35 } },
    { box: [0.045, 0.062, 0.2], at: [0, 0.134, 0.09], round: 0.01, material: { of: "plastic", color: "#23272e", rough: 0.4 } },
    { box: [0.03, 0.02, 0.12], at: [0, 0.196, 0.09], round: 0.004, material: "steel" },
    // The balls are in a box above it.
    { ball: [0.043, 0.044, 0.07], at: [0, 0.212, 0.06], material: { of: "plastic", color: "#2b3a52", rough: 0.2 } },
    { box: [0.032, 0.125, 0.046], at: [0, 0.018, 0.13], turn: [0, 14, 0], round: 0.01, material: "rubber" },
    { box: [0.026, 0.1, 0.034], at: [0, 0.045, -0.02], round: 0.01, material: "rubber" },
    { cylinder: [0.026, 0.16], at: [0, 0.075, 0.28], turn: [0, -90, 0], material: { color: "#c9ced6", metal: true, rough: 0.3 } },
  ],
})
