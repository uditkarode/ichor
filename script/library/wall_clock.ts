import { each, model } from "ichor"

const [w, d] = [0.32, 0.05]
const ink = { color: "#141518", rough: 0.6 } as const

/** A hand that points to so many minutes, with its length and width. */
const hand = (minutes: number, long: number, wide: number, z: number) => ({
  parts: [{ outline: [[-wide / 2, -long * 0.2], [wide / 2, -long * 0.2], [wide * 0.32, long], [-wide * 0.32, long]], depth: 0.001, material: ink }],
  at: [0, 0, z], turn: [0, 0, -minutes * 6],
} as const)

export default model({
  size: [w, w, d],
  hold: { grip: "two_hands", at: [0, 0.16, 0] },
  weight: 0.8,
  made_of: "plastic",
  stands: "wall",
  words: "clock, round clock, station clock, kitchen clock",
  parts: [
    // The case, lying on its back while it is turned, and the glass over the face.
    { parts: [
      { lathe: [[0.14, 0], [0.156, 0.004], [0.16, 0.014], [0.16, 0.036], [0.155, 0.047], [0.147, 0.049], [0.1425, 0.044], [0.1425, 0.018], [0, 0.018]], round: 0.002, material: { of: "plastic", color: "#22262a", rough: 0.32 } },
      { cylinder: [0.1425, 0.002], at: [0, 0.018, 0], material: { of: "paper", color: "#e9e5d8" } },
    ], at: [0, w / 2, d / 2], turn: [0, -90, 0] },
    { parts: [
      each(60, i => ({ parts: [{ box: i % 5 === 0 ? [0.0042, 0.013, 0.0006] : [0.0014, 0.0065, 0.0006], at: [0, i % 5 === 0 ? 0.1215 : 0.128, 0], material: ink }], turn: [0, 0, i * 6] })),
      each(12, i => ({ text: `${i + 1}`, height: 0.019, at: [-0.103 * Math.sin((i + 1) * Math.PI / 6), 0.103 * Math.cos((i + 1) * Math.PI / 6) - 0.0095, 0], material: ink })),
      hand(50.7, 0.068, 0.009, -0.004),
      hand(8, 0.106, 0.0065, -0.0065),
      { parts: [{ box: [0.0016, 0.145, 0.0008], at: [0, -0.034, 0], material: { color: "#b3261a", rough: 0.4 } }], at: [0, 0, -0.009], turn: [0, 0, -186] },
      { lathe: [[0.006, 0], [0.006, 0.0105], [0.004, 0.012], [0, 0.012]], turn: [0, -90, 0], material: { color: "#b3261a", rough: 0.4 } },
    ], at: [0, w / 2, d / 2 - 0.0205] },
  ],
})
