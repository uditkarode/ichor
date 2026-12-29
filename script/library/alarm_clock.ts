import { each, model } from "ichor"

const paint = { of: "plastic", color: "#22506b", rough: 0.3 } as const
const ink = { color: "#16181b", rough: 0.6 } as const

export default model({
  size: [0.112, 0.165, 0.056],
  hold: { grip: "around", at: [0, 0.07, 0], thumb: "top" },
  weight: 0.35,
  made_of: "metal",
  stands: "floor",
  words: "bedside clock, bell clock",
  parts: [
    // A drum on two feet, with bells and a hammer on top.
    { parts: [
      { lathe: [[0, 0], [0.043, 0.001], [0.05, 0.006], [0.0515, 0.012], [0.0515, 0.042], [0.053, 0.044], [0.053, 0.05], [0.049, 0.0525], [0.0455, 0.049], [0.0455, 0.043], [0, 0.043]], round: 0.0012, material: paint },
      { lathe: [[0.0532, 0.0425], [0.0545, 0.0445], [0.0545, 0.049], [0.051, 0.0527], [0.0468, 0.0505], [0.05, 0.051], [0.0532, 0.0482], [0.0532, 0.0425]], round: 0.0003, material: "brass" },
      { cylinder: [0.0455, 0.001], at: [0, 0.043, 0], material: { of: "paper", color: "#ece7d8" } },
      { lathe: [[0.007, 0], [0.007, 0.004], [0, 0.004]], at: [0.016, -0.003, 0.012], material: "brass" },
    ], at: [0, 0.069, 0.026], turn: [0, -90, 0] },
    { parts: [
      each(60, i => ({ parts: [{ box: i % 5 === 0 ? [0.0014, 0.004, 0.0003] : [0.0005, 0.0025, 0.0003], at: [0, i % 5 === 0 ? 0.0395 : 0.041, 0], material: ink }], turn: [0, 0, i * 6] })),
      each(12, i => ({ text: `${i + 1}`, height: 0.0068, at: [-0.0335 * Math.sin((i + 1) * Math.PI / 6), 0.0335 * Math.cos((i + 1) * Math.PI / 6) - 0.0034, 0], material: ink })),
      { parts: [{ outline: [[-0.0014, -0.004], [0.0014, -0.004], [0.0022, 0.013], [0, 0.022], [-0.0022, 0.013]], depth: 0.0005, material: ink }], at: [0, 0, -0.0015], turn: [0, 0, -210] },
      { parts: [{ outline: [[-0.0012, -0.005], [0.0012, -0.005], [0.0016, 0.02], [0, 0.034], [-0.0016, 0.02]], depth: 0.0005, material: ink }], at: [0, 0, -0.0024], turn: [0, 0, 0] },
      { lathe: [[0.0026, 0], [0.0026, 0.0035], [0, 0.004]], turn: [0, -90, 0], material: "brass" },
    ], at: [0, 0.069, -0.018] },
    each([-1, 1], x => [
      { lathe: [[0.0042, 0], [0.005, 0.002], [0.0032, 0.014], [0.003, 0.03]], at: [x * 0.036, 0, 0.002], turn: [0, 0, x * 18], material: "brass" },
      { parts: [
        { cylinder: [0.0018, 0.014], at: [0, -0.012, 0], material: "steel" },
        { lathe: [[0.0268, 0], [0.0255, 0.008], [0.018, 0.0168], [0.006, 0.0205], [0, 0.0208], [0, 0.0196], [0.006, 0.0193], [0.0172, 0.0156], [0.0243, 0.0074], [0.0256, 0], [0.0268, 0]], round: 0.0003, material: "brass" },
        { lathe: [[0.0034, 0.0205], [0.0034, 0.0225], [0.0014, 0.0245], [0, 0.0248]], material: "steel" },
      ], at: [x * 0.03, 0.1225, 0.002], turn: [0, 0, x * -26] },
      { tube: [[x * 0.013, 0.118, 0.002], [x * 0.0145, 0.152, 0.002], [0, 0.1645, 0.002]], radius: 0.0016, material: "steel" },
    ]),
    { cylinder: [0.0013, 0.03], at: [0, 0.118, 0.002], material: "steel" },
    { cylinder: [0.0042, 0.013], round: 0.001, at: [0.0065, 0.147, 0.002], turn: [0, 0, 90], material: "steel" },
  ],
})
