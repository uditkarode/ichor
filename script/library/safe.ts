import { each, model } from "ichor"

const paint = { of: "iron", color: "#3a4038", rough: 0.42 } as const
const [w, h, d] = [0.5, 0.62, 0.5]
const front = -d / 2

export default model({
  size: [w, h, d],
  weight: 90,
  made_of: "metal",
  stands: "floor",
  handle: [0, 0.24, -0.27],
  words: "strongbox, vault, steel safe, bank safe",
  parts: [
    { box: [w, h - 0.03, d - 0.05], round: 0.012, at: [0, 0.03, 0.025], material: paint },
    each([-1, 1], x => each([-1, 1], z => ({ cylinder: [0.028, 0.032], at: [x * (w / 2 - 0.05), 0, z * (d / 2 - 0.07)], material: "rubber" }))),
    // The frame around the door, and the door in it.
    {
      outline: [[-w / 2 + 0.012, 0.042], [w / 2 - 0.012, 0.042], [w / 2 - 0.012, h - 0.012], [-w / 2 + 0.012, h - 0.012]],
      holes: [[[-w / 2 + 0.045, 0.075], [w / 2 - 0.045, 0.075], [w / 2 - 0.045, h - 0.045], [-w / 2 + 0.045, h - 0.045]]],
      depth: 0.03, corners: 0.012, round: 0.004, at: [0, 0, front + 0.05], material: paint,
    },
    { box: [w - 0.1, h - 0.13, 0.03], round: 0.005, at: [0, 0.08, front + 0.042], material: paint },
    each([0.17, 0.47], y => ({ cylinder: [0.011, 0.07], round: 0.003, at: [w / 2 - 0.042, y - 0.035, front + 0.03], material: "steel" })),
    // The dial with its marks.
    {
      at: [0, 0.38, front + 0.028], turn: [0, -90, 0],
      parts: [
        { lathe: [[0.047, 0], [0.047, 0.004], [0.044, 0.007], [0.036, 0.008], [0, 0.008]], material: "steel" },
        { lathe: [[0.034, 0.008], [0.034, 0.014], [0.031, 0.016], [0.0215, 0.017], [0.0205, 0.03], [0.018, 0.034], [0, 0.035]], material: { of: "plastic", color: "#141414", rough: 0.35 } },
        each(20, i => ({ parts: [{ box: [0.0012, 0.0006, i % 5 ? 0.003 : 0.006], at: [0, 0.0078, 0.04], material: { color: "#101010" } }], turn: [i * 18, 0, 0] })),
      ],
    },
    // The handle with three spokes.
    {
      at: [0, 0.24, front + 0.028], turn: [0, -90, 0],
      parts: [
        { lathe: [[0.026, 0], [0.026, 0.004], [0.013, 0.008], [0.011, 0.03], [0.016, 0.034], [0.016, 0.048], [0, 0.052]], material: "steel" },
        each(3, i => ({ parts: [{ lathe: [[0.0055, 0.01], [0.0045, 0.06], [0.0085, 0.068], [0.0095, 0.082], [0, 0.092]], turn: [0, 90, 0], at: [0, 0.041, 0], material: "steel" }], turn: [i * 120, 0, 0] })),
      ],
    },
    // The plate of its maker.
    { box: [0.09, 0.028, 0.002], round: 0.0006, at: [0, 0.49, front + 0.0265], material: "brass" },
    { text: "GRANIT", height: 0.0105, at: [0, 0.4985, front + 0.0255], material: { color: "#1a1408" } },
  ],
})
