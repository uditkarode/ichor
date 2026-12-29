import { each, model } from "ichor"

const [w, h, d] = [0.56, 0.42, 0.18]
const hide = { of: "leather", color: "#6b4023" } as const
const trim = { of: "leather", color: "#3a2114" } as const

export default model({
  size: [w, h, d],
  hold: { grip: "handle", at: [0, 0.41, 0], thumb: "left", thick: 0.019 },
  weight: 5,
  made_of: "fabric",
  stands: "floor",
  words: "leather suitcase, luggage, travel case, baggage",
  parts: [
    // Two shells that meet in a seam, with corners of darker leather.
    each([-1, 1], z => ({ box: [w, 0.366, 0.083], round: 0.012, swell: 0.004, at: [0, 0.006, z * 0.0428], material: hide })),
    { box: [w - 0.01, 0.356, 0.02], round: 0.002, at: [0, 0.011, 0], material: { color: "#1c120b", rough: 0.7 } },
    each([-1, 1], x => each([-1, 1], z => each([0, 1], y => ({ parts: [{ box: [0.062, 0.062, 0.074], round: 0.013, material: trim }], at: [x * (w / 2 - 0.029), y === 0 ? 0.0035 : 0.3125, z * 0.0495] })))),
    // Straps around it with their buckles.
    each([-1, 1], x => [
      { outline: [[-0.0885, 0.0015], [0.0885, 0.0015], [0.0885, 0.3765], [-0.0885, 0.3765]], holes: [[[-0.0845, 0.0055], [0.0845, 0.0055], [0.0845, 0.3725], [-0.0845, 0.3725]]], depth: 0.034, corners: 0.014, round: 0.001, at: [x * 0.15, 0, 0], turn: [90, 0, 0], material: trim },
      { parts: [
        { outline: [[-0.023, -0.016], [0.023, -0.016], [0.023, 0.016], [-0.023, 0.016]], holes: [[[-0.018, -0.011], [0.018, -0.011], [0.018, 0.011], [-0.018, 0.011]]], depth: 0.004, corners: 0.004, round: 0.0014, material: "brass" },
        { box: [0.003, 0.024, 0.003], round: 0.001, at: [0, -0.009, -0.002], material: "brass" },
        each(3, i => ({ cylinder: [0.002, 0.001], at: [0, -0.04 - i * 0.022, 0.0012], turn: [0, -90, 0], material: { color: "#120a05" } })),
      ], at: [x * 0.15, 0.27, -0.0905] },
    ]),
    // Locks and the handle on top.
    each([-1, 1], x => ({ parts: [
      { box: [0.044, 0.005, 0.034], round: 0.0015, material: "brass" },
      { box: [0.02, 0.006, 0.026], round: 0.002, at: [0, 0.003, -0.002], material: "brass" },
    ], at: [x * 0.082, 0.372, 0] })),
    each([-1, 1], x => ({ ring: [0.011, 0.0025], at: [x * 0.0555, 0.385, 0], turn: [0, 0, 90], material: "brass" })),
    { tube: [[-0.057, 0.388, 0], [-0.046, 0.408, 0], [0, 0.4135, 0], [0.046, 0.408, 0], [0.057, 0.388, 0]], radius: [0.0055, 0.0085, 0.0095, 0.0085, 0.0055], flat: 0.62, material: trim },
  ],
})
