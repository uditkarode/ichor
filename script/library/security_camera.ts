import { each, model } from "ichor"

const [w, h, d] = [0.11, 0.24, 0.36]
const white = { of: "plastic", color: "#d8d9d6", rough: 0.32 } as const
const black = { color: "#0d0e10", rough: 0.3 } as const

export default model({
  size: [w, h, d],
  weight: 0.9,
  made_of: "plastic",
  stands: "wall",
  words: "cctv, cctv camera, surveillance camera, wall camera, camera",
  parts: [
    // The plate on the wall, an arm with its joints, and a cable.
    { parts: [
      { lathe: [[0.042, 0], [0.0435, 0.002], [0.0435, 0.011], [0.04, 0.015], [0.017, 0.018], [0.014, 0.022], [0.0125, 0.034], [0, 0.034]], round: 0.001, material: white },
      each(3, i => ({ parts: [{ lathe: [[0.0042, 0], [0.0036, 0.0016], [0, 0.0022]], at: [0, 0.0148, -0.031], material: "steel" }], turn: [i * 120, 0, 0] })),
    ], at: [0, 0.048, d / 2], turn: [0, -90, 0] },
    { tube: [[0, 0.048, d / 2 - 0.03], [0, 0.05, 0.085], [0, 0.082, 0.045], [0, 0.128, 0.04]], radius: 0.0105, bend: 0.03, material: white },
    { ball: 0.017, at: [0, 0.112, 0.04], material: white },
    { tube: [[0.018, 0.03, d / 2 - 0.004], [0.02, 0.028, 0.13], [0.018, 0.09, 0.112], [0.012, 0.155, 0.13], [0.006, 0.165, 0.112]], radius: 0.0034, material: "rubber" },
    // The body looks down a little under its roof.
    { parts: [
      { box: [0.03, 0.012, 0.06], round: 0.003, at: [0, -0.006, 0.015], material: white },
      { outline: [[-0.034, 0], [0.034, 0], [0.04, 0.006], [0.04, 0.056], [0.034, 0.066], [-0.034, 0.066], [-0.04, 0.056], [-0.04, 0.006]], depth: 0.2, corners: 0.007, round: 0.004, at: [0, 0.004, -0.045], material: white },
      { outline: [[-0.0465, 0.05], [-0.0445, 0.05], [-0.0445, 0.062], [-0.036, 0.0735], [0.036, 0.0735], [0.0445, 0.062], [0.0445, 0.05], [0.0465, 0.05], [0.0465, 0.063], [0.037, 0.0755], [-0.037, 0.0755], [-0.0465, 0.063]], depth: 0.25, corners: 0.003, round: 0.0006, at: [0, 0.004, -0.058], material: white },
      // The front: dark glass, a ring of small lamps, the lens, and a red light.
      { outline: [[-0.0345, 0.005], [0.0345, 0.005], [0.0345, 0.061], [-0.0345, 0.061]], depth: 0.004, corners: 0.008, round: 0.001, at: [0, 0.004, -0.1455], material: { color: "#050506", rough: 0.08 } },
      { parts: [
        { lathe: [[0.0195, 0], [0.0195, 0.007], [0.0175, 0.0085], [0.0165, 0.007], [0.0125, 0.003]], round: 0.0008, material: black },
        { lathe: [[0.0128, 0.002], [0.0105, 0.0052], [0.006, 0.0072], [0, 0.0079]], material: { color: "#10172e", rough: 0.03 } },
        each(10, i => ({ parts: [{ cylinder: [0.0022, 0.0012], at: [0, -0.0004, -0.0245], material: { color: "#5b1a1a", rough: 0.15 } }], turn: [i * 36, 0, 0] })),
      ], at: [0, 0.037, -0.1475], turn: [0, -90, 0] },
      { cylinder: [0.0019, 0.0012], at: [-0.0275, 0.0145, -0.147], turn: [0, -90, 0], material: { color: "#ff2a18", glow: 5000 } },
    ], at: [0, 0.148, 0.03], turn: [0, -13, 0] },
  ],
})
