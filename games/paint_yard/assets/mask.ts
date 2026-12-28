import { model } from "ichor"

export default model({
  size: [0.18, 0.21, 0.1],
  words: "paintball mask, goggles",
  parts: [
    // The glass before the eyes in its frame, and the guard over nose and mouth.
    { box: [0.17, 0.085, 0.07], at: [0, 0.125, 0.012], round: 0.028, material: { of: "plastic", color: "#1d2128", rough: 0.5 } },
    { box: [0.14, 0.058, 0.03], at: [0, 0.138, -0.026], round: 0.014, material: { of: "plastic", color: "#c46a1c", rough: 0.08 } },
    { box: [0.13, 0.115, 0.085], at: [0, 0.012, 0.003], round: 0.035, material: { of: "plastic", color: "#23272e", rough: 0.55 } },
    { box: [0.06, 0.006, 0.012], at: [0, 0.055, -0.037], material: { color: "#0a0b0d", rough: 0.9 } },
    { box: [0.06, 0.006, 0.012], at: [0, 0.038, -0.036], material: { color: "#0a0b0d", rough: 0.9 } },
    { box: [0.05, 0.006, 0.012], at: [0, 0.07, -0.036], material: { color: "#0a0b0d", rough: 0.9 } },
  ],
})
