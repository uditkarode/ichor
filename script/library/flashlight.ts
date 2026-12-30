import { each, model } from "ichor"

const body = { color: "#1d1f22", rough: 0.38, metal: true } as const
const r = 0.022

export default model({
  size: [0.044, 0.044, 0.19],
  hold: { grip: "ahead", at: [0, 0.022, 0.04], thumb: "front", thick: 0.028 },
  weight: 0.25,
  made_of: "metal",
  stands: "floor",
  body: "thin",
  words: "electric torch, hand lamp, led flashlight, pocket lamp",
  parts: [
    // It lies on its side and shines to the front.
    { parts: [
      { lathe: [[0.0105, 0], [0.0135, 0.0015], [0.014, 0.004], [0.014, 0.126], [0.0155, 0.131], [0.0215, 0.146], [r, 0.151], [r, 0.186], [0.0205, 0.19], [0.0185, 0.19], [0.0185, 0.186], [0.011, 0.168], [0.004, 0.16], [0, 0.16]], round: 0.0008, material: body },
      { lathe: [[0.0186, 0.1855], [0.0111, 0.1682], [0.0042, 0.1604], [0, 0.1604]], material: { color: "#d8dadb", rough: 0.1, metal: true } },
      // The lens is what shines, straight ahead.
      { cylinder: [0.0184, 0.0012], round: 0.0003, at: [0, 0.1862, 0], lens: "top", material: { color: "#fff4dc", glow: 330000, beam: 25 } },
      // Grooves for the hand, cooling rings, and cuts in the edge of the head.
      each(9, i => ({ ring: [0.0138, 0.0009], at: [0, 0.018 + i * 0.0095, 0], material: { color: "#0f1011", rough: 0.6 } })),
      each(20, i => ({ parts: [{ box: [0.0016, 0.086, 0.0012], round: 0.0005, at: [0, 0.016, -0.0139], material: body }], turn: [i * 18, 0, 0] })),
      each(3, i => ({ ring: [r - 0.0002, 0.0009], at: [0, 0.157 + i * 0.0045, 0], material: { color: "#0f1011", rough: 0.6 } })),
      each(12, i => ({ parts: [{ box: [0.0045, 0.006, 0.0016], round: 0.0007, at: [0, 0.18, -r + 0.0003], material: { color: "#8f9294", rough: 0.3, metal: true } }], turn: [i * 30, 0, 0] })),
      { parts: [{ outline: [[-0.0055, -0.0085], [0.0055, -0.0085], [0.0055, 0.0085], [-0.0055, 0.0085]], depth: 0.004, corners: 0.0052, round: 0.0014, material: "rubber" }], at: [0, 0.12, 0.0138] },
      { ring: [0.004, 0.0009], at: [0, -0.001, 0.008], turn: [0, 0, 90], material: "steel" },
    ], at: [0, r, 0.095], turn: [0, -90, 0] },
  ],
})
