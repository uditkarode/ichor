import { each, model } from "ichor"

const [w, h, d] = [0.32, 0.215, 0.3]
const metal = { color: "#8f9193", rough: 0.34, metal: true } as const
const u = 0.0186
const front = -d / 2

export default model({
  size: [w, h, d],
  hold: { grip: "two_hands", at: [0, 0.015, 0] },
  weight: 1.8,
  made_of: "metal",
  stands: "floor",
  words: "notebook computer, portable computer, laptop computer",
  parts: [
    // The base with its keys and the pad.
    { outline: [[-w / 2, 0], [w / 2, 0], [w / 2, 0.215], [-w / 2, 0.215]], depth: 0.013, corners: 0.01, round: 0.003, at: [0, 0.0085, front], turn: [0, 90, 0], material: metal },
    { outline: [[-7.35 * u, 0], [7.35 * u, 0], [7.35 * u, 5.4 * u], [-7.35 * u, 5.4 * u]], depth: 0.0006, corners: 0.003, at: [0, 0.0151, front + 0.097], turn: [0, 90, 0], material: { color: "#2a2b2d", rough: 0.6 } },
    each(5, r => each(r === 4 ? [1, 1, 1, 1.25, 5.5, 1.25, 1, 1, 1] : r === 3 ? [2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2] : r === 2 ? [1.75, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1.25] : [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1], (wide, i) => {
      const line = r === 4 ? [1, 1, 1, 1.25, 5.5, 1.25, 1, 1, 1] : r === 3 ? [2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2] : r === 2 ? [1.75, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1.25] : [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
      const all = line.reduce((a, b) => a + b, 0)
      const to = line.slice(0, i).reduce((a, b) => a + b, 0) + wide / 2
      return { box: [wide * 14 / all * u - 0.0024, 0.0016, u - 0.0024], round: 0.0006, at: [(7 - to * 14 / all) * u, 0.0153, front + 0.097 + (4.7 - r * 1.0) * u], material: { of: "plastic", color: "#121314", rough: 0.55 } }
    })),
    { outline: [[-0.055, 0], [0.055, 0], [0.055, 0.07], [-0.055, 0.07]], depth: 0.0007, corners: 0.004, round: 0.0003, at: [0, 0.0151, front + 0.016], turn: [0, 90, 0], material: { color: "#a2a4a6", rough: 0.28, metal: true } },
    each([-1, 1], x => each([0.02, 0.19], z => ({ cylinder: [0.006, 0.002], at: [x * 0.13, 0, front + z], material: "rubber" }))),
    { cylinder: [0.0052, 0.26], round: 0.001, at: [0.13, 0.0125, front + 0.216], turn: [0, 0, 90], material: { color: "#2a2b2d", rough: 0.5 } },
    // The lid leans back.
    { parts: [
      { outline: [[-w / 2, 0.002], [w / 2, 0.002], [w / 2, 0.212], [-w / 2, 0.212]], depth: 0.0055, corners: 0.01, round: 0.0016, at: [0, 0, 0.001], material: metal },
      { outline: [[-w / 2 + 0.003, 0.006], [w / 2 - 0.003, 0.006], [w / 2 - 0.003, 0.209], [-w / 2 + 0.003, 0.209]], depth: 0.0008, corners: 0.008, at: [0, 0, -0.002], material: { color: "#08090a", rough: 0.12 } },
      { box: [w - 0.022, 0.182, 0.0006], at: [0, 0.019, -0.0025], material: { color: "#33586b", rough: 0.12, glow: 260 } },
      { box: [0.17, 0.12, 0.0006], round: 0.0002, at: [0.03, 0.05, -0.003], material: { color: "#e4e7e8", rough: 0.12, glow: 400 } },
      { box: [0.17, 0.008, 0.0006], at: [0.03, 0.162, -0.0034], material: { color: "#7e8b97", rough: 0.12, glow: 180 } },
      each(8, i => ({ box: [0.14 - (i * 17 % 5) * 0.016, 0.0028, 0.0004], at: [0.104 - (0.14 - (i * 17 % 5) * 0.016) / 2, 0.15 - i * 0.0115, -0.0034], material: { color: "#44515b", rough: 0.12, glow: 40 } })),
      { cylinder: [0.0015, 0.0004], at: [0, 0.204, -0.0024], turn: [0, -90, 0], material: { color: "#1c2a44", rough: 0.1 } },
    ], at: [0, 0.0135, front + 0.217], turn: [0, 20, 0] },
  ],
})
