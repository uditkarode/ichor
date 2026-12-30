import { each, model } from "ichor"

const [w, h, d] = [0.7, 0.55, 0.55]
const wood = { of: "pine", color: "#a98350", rough: 0.75 } as const

export default model({
  size: [w, h, d],
  hold: { grip: "two_hands", at: [0, 0.25, 0] },
  weight: 18,
  made_of: "wood",
  stands: "floor",
  words: "crate, box, wooden box, shipping crate, cargo crate",
  parts: [
    // A dark box behind the gaps of the boards.
    { box: [w - 0.045, h - 0.03, d - 0.045], at: [0, 0.015, 0], material: { color: "#1d1409", rough: 0.9 } },
    each([-1, 1], z => each(4, i => ({ box: [w - 0.03, h / 4 - 0.008, 0.016], round: 0.002, at: [0, i * (h / 4) + 0.004, z * (d / 2 - 0.024)], turn: [0, 0, [0.4, -0.3, 0.2, -0.5][i]! * z], grain: "x", material: wood }))),
    each([-1, 1], x => each(4, i => ({ box: [0.016, h / 4 - 0.009, d - 0.05], round: 0.002, at: [x * (w / 2 - 0.024), i * (h / 4) + 0.0045, 0], grain: "z", material: wood }))),
    each(5, i => ({ box: [w - 0.03, 0.015, d / 5 - 0.007], round: 0.002, at: [0, h - 0.016, (i - 2) * (d / 5 - 0.003)], grain: "x", material: wood })),
    // A frame on each side, with a board from corner to corner.
    each([-1, 1], z => [
      each([-1, 1], x => ({ box: [0.075, h, 0.016], round: 0.0025, at: [x * (w / 2 - 0.0375), 0, z * (d / 2 - 0.008)], material: wood })),
      each([0, h - 0.075], y => ({ box: [w - 0.152, 0.075, 0.016], round: 0.0025, at: [0, y, z * (d / 2 - 0.008)], grain: "x", material: wood })),
      { box: [0.665, 0.07, 0.015], round: 0.0025, at: [0, h / 2 - 0.032, z * (d / 2 - 0.0085)], turn: [0, 0, 36 * z], grain: "x", material: wood },
      each([-1, 1], x => each([0.02, 0.055, h - 0.055, h - 0.02], y => ({ lathe: [[0.0045, 0], [0.0035, 0.001], [0, 0.0012]], at: [x * (w / 2 - 0.038), y, z * d / 2], turn: [0, z * 90, 0], material: "iron" }))),
    ]),
    each([-1, 1], x => each([-1, 1], z => ({ box: [0.016, h, 0.07], round: 0.0025, at: [x * (w / 2 - 0.008), 0, z * (d / 2 - 0.052)], material: wood }))),
    each([-1, 1], x => each([0, h - 0.075], y => ({ box: [0.016, 0.075, d - 0.176], round: 0.0025, at: [x * (w / 2 - 0.008), y, 0], grain: "z", material: wood }))),
  ],
})
