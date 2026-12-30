import { each, model } from "ichor"

export default model({
  size: [0.72, 0.2, 0.72],
  made_of: "plastic",
  words: "drone, quadcopter",
  parts: [
    { ball: [0.13, 0.06, 0.17], at: [0, 0.05, 0], material: { of: "plastic", color: "#e8e4da", rough: 0.3 } },
    { ball: 0.036, at: [0, 0.055, -0.15], material: { color: "#ff7a1f", glow: 9000 } },
    { box: [0.62, 0.016, 0.03], at: [0, 0.11, 0], turn: [45, 0, 0], material: "steel" },
    { box: [0.62, 0.016, 0.03], at: [0, 0.11, 0], turn: [-45, 0, 0], material: "steel" },
    each([[-1, -1], [1, -1], [1, 1], [-1, 1]] as const, ([x, z]) => ({
      parts: [
        { ring: [0.125, 0.007], at: [0, 0.135, 0], material: { color: "#ff7a1f", rough: 0.4 } },
        { cylinder: [0.012, 0.05], at: [0, 0.1, 0], material: "rubber" },
        { box: [0.22, 0.003, 0.018], at: [0, 0.146, 0], turn: [x * 30 + z * 50, 0, 0], material: { color: "#30343a" } },
      ],
      at: [x * 0.215, 0, z * 0.215],
    })),
  ],
})
