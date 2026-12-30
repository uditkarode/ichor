import { each, model } from "ichor"

export default model({
  size: [0.05, 0.088, 0.026],
  hold: { grip: "around", at: [0, 0.025, 0], thumb: "top" },
  weight: 0.25,
  made_of: "metal",
  stands: "floor",
  words: "lock, brass lock, brass padlock",
  parts: [
    // Plates of brass in a body, a shackle of steel, and the keyhole in front.
    { outline: [[-0.025, 0.006], [-0.018, 0], [0.018, 0], [0.025, 0.006], [0.025, 0.04], [0.02, 0.0455], [-0.02, 0.0455], [-0.025, 0.04]], depth: 0.024, corners: 0.004, round: 0.0025, material: "brass" },
    each(6, i => ({ outline: [[-0.02505, -0.01205], [0.02505, -0.01205], [0.02505, 0.01205], [-0.02505, 0.01205]], depth: 0.0006, corners: 0.0026, at: [0, 0.0088 + i * 0.0055, 0], turn: [0, 90, 0], material: { of: "brass", color: "#4d3710", rough: 0.6 } })),
    { tube: [[-0.0155, 0.034, 0], [-0.0155, 0.068, 0], [-0.0105, 0.0805, 0], [0, 0.0845, 0], [0.0105, 0.0805, 0], [0.0155, 0.068, 0], [0.0155, 0.034, 0]], radius: 0.0036, material: { color: "#a9acae", rough: 0.18, metal: true } },
    each([-1, 1], x => ({ lathe: [[0.0036, 0.044], [0.0058, 0.0445], [0.0058, 0.0464], [0.0036, 0.0472]], round: 0.0004, at: [x * 0.0155, 0, 0], material: "brass" })),
    { parts: [
      { lathe: [[0.0098, 0], [0.0098, 0.0008], [0.0086, 0.0014], [0.008, 0.0008], [0, 0.0008]], round: 0.0003, material: "steel" },
      { cylinder: [0.0021, 0.0004], at: [0, 0.0007, 0.0014], material: { color: "#060606", rough: 0.9 } },
      { box: [0.0017, 0.0004, 0.006], at: [0, 0.0007, -0.0018], material: { color: "#060606", rough: 0.9 } },
    ], at: [0, 0.018, -0.0118], turn: [0, -90, 0] },
    { text: "SECURE", height: 0.0042, at: [0, 0.0325, -0.0119], material: { color: "#2b1d06", rough: 0.6 } },
    each([-1, 1], x => each([0.005, 0.0405], y => ({ lathe: [[0.0016, 0], [0.0012, 0.0005], [0, 0.0006]], at: [x * 0.0185, y, -0.012], turn: [0, -90, 0], material: "brass" }))),
  ],
})
