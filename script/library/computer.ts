import { each, model } from "ichor"

const [w, h, d] = [0.2, 0.44, 0.45]
const front = -d / 2 + 0.022
const metal = { color: "#1c1e20", rough: 0.45 } as const
const face = { of: "plastic", color: "#1b1c1e", rough: 0.5 } as const

export default model({
  size: [w, h, d],
  hold: { grip: "two_hands", at: [0, 0.15, 0] },
  weight: 8,
  made_of: "metal",
  stands: "floor",
  words: "pc, pc tower, desktop computer, server, computer case, workstation",
  parts: [
    each([-1, 1], x => each([-1, 1], z => ({ cylinder: [0.014, 0.014], round: 0.003, at: [x * 0.07, 0, z * 0.17], material: "rubber" }))),
    { box: [w - 0.008, h - 0.012, d - 0.026], round: 0.002, at: [0, 0.012, 0.013], material: metal },
    each([-1, 1], x => ({ box: [0.004, h - 0.02, d - 0.034], round: 0.0015, at: [x * (w / 2 - 0.003), 0.016, 0.015], material: metal })),
    // The front: a drive, buttons, sockets, and a grille that air goes in through.
    { box: [w, h - 0.01, 0.024], round: 0.006, at: [0, 0.01, front - 0.01], material: face },
    { box: [0.148, 0.041, 0.004], round: 0.0012, at: [0, 0.372, front - 0.0225], material: { of: "plastic", color: "#2f3236", rough: 0.4 } },
    { box: [0.128, 0.013, 0.003], round: 0.0008, at: [0, 0.389, front - 0.0245], material: face },
    { box: [0.012, 0.0045, 0.003], round: 0.0008, at: [-0.058, 0.377, front - 0.0245], material: metal },
    { parts: [{ lathe: [[0.0125, 0], [0.0125, 0.003], [0.0105, 0.0042], [0.0105, 0.002], [0, 0.002]], round: 0.0005, material: "steel" }, { cylinder: [0.009, 0.0035], round: 0.001, material: metal }], at: [0.055, 0.337, front - 0.0205], turn: [0, -90, 0] },
    { cylinder: [0.0022, 0.0012], round: 0.0004, at: [0.032, 0.337, front - 0.0215], turn: [0, -90, 0], material: { color: "#4aa8ff", glow: 3000 } },
    each([0, 1], i => [
      { box: [0.016, 0.0072, 0.001], round: 0.0004, at: [-0.012 - i * 0.022, 0.3335, front - 0.0222], grain: "x", material: "steel" },
      { box: [0.0135, 0.005, 0.001], at: [-0.012 - i * 0.022, 0.3346, front - 0.0226], material: { color: "#0d1a2c" } },
    ]),
    each(2, i => ({ cylinder: [0.0035, 0.001], at: [-0.058 - i * 0.013, 0.337, front - 0.0216], turn: [0, -90, 0], material: { color: i === 0 ? "#2f6f3a" : "#8a2f4a" } })),
    each(13, i => ({ box: [0.15, 0.0085, 0.004], round: 0.0016, at: [0, 0.052 + i * 0.0205, front - 0.0225], material: metal })),
    each(12, i => ({ box: [0.15, 0.012, 0.0006], at: [0, 0.0605 + i * 0.0205, front - 0.0221], material: { color: "#050505", rough: 0.9 } })),
    // The back: a fan, the power supply, and cards.
    { parts: [
      { box: [0.09, 0.15, 0.002], round: 0.0008, at: [-0.04, 0.24, 0], material: "steel" },
      { ring: [0.043, 0.0016], at: [0.035, 0.32, 0.001], turn: [0, 90, 0], material: "steel" },
      each([0.034, 0.024, 0.014, 0.005], r => ({ ring: [r, 0.0008], at: [0.035, 0.32, 0.001], turn: [0, 90, 0], material: "steel" })),
      { cylinder: [0.041, 0.001], at: [0.035, 0.32, 0], turn: [0, 90, 0], material: { color: "#060606", rough: 0.9 } },
      { box: [0.15, 0.086, 0.002], round: 0.0008, at: [0, 0.025, 0], material: { color: "#8d8f90", rough: 0.4, metal: true } },
      { box: [0.026, 0.02, 0.002], round: 0.001, at: [-0.045, 0.055, 0.001], material: { color: "#101010" } },
      each(5, i => ({ box: [0.1, 0.014, 0.0015], round: 0.0006, at: [-0.03, 0.135 + i * 0.0195, 0.0003], grain: "x", material: "steel" })),
    ], at: [0, 0, d / 2 + 0.0005] },
  ],
})
