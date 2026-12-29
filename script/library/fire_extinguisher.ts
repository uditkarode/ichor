import { each, model } from "ichor"

const red = { color: "#a5140e", rough: 0.24 } as const
const black = { of: "plastic", color: "#141516", rough: 0.4 } as const

export default model({
  size: [0.22, 0.54, 0.17],
  hold: { grip: "handle", at: [0.045, 0.475, 0], thumb: "left", thick: 0.03 },
  weight: 9,
  made_of: "metal",
  stands: "floor",
  words: "red extinguisher, extinguisher",
  parts: [
    { lathe: [[0.074, 0], [0.076, 0.003], [0.076, 0.028], [0.0735, 0.03]], round: 0.001, material: black },
    { lathe: [[0.0735, 0.026], [0.075, 0.034], [0.075, 0.365], [0.069, 0.394], [0.048, 0.418], [0.026, 0.428], [0.0195, 0.436], [0.0195, 0.446], [0, 0.446]], material: red },
    // The label with drawn steps, around the front.
    { lathe: [[0.0751, 0.13], [0.0754, 0.1304], [0.0754, 0.3096], [0.0751, 0.31]], round: 0.0002, material: { of: "paper", color: "#ddd9cd" } },
    each([..."FOAM"], (text, i) => ({ parts: [{ text, height: 0.024, at: [0, 0.273, -0.0752], material: { color: "#a5140e", rough: 0.5 } }], turn: [(1.5 - i) * 17, 0, 0] })),
    each(3, i => ({ parts: [
      { box: [0.021, 0.036, 0.0008], round: 0.0003, at: [0, 0.214, -0.0754], material: { color: "#23282c", rough: 0.6 } },
      { text: `${i + 1}`, height: 0.02, at: [0, 0.222, -0.0757], material: { color: "#e8e5da", rough: 0.6 } },
    ], turn: [(1 - i) * 20, 0, 0] })),
    each(5, r => each(11, i => ({ parts: [{ box: [0.0068, 0.0022, 0.0004], at: [0, 0.196 - r * 0.0115, -0.0755], material: { color: "#4a4d4f", rough: 0.7 } }], turn: [(i - 5) * 5.2, 0, 0] }))),
    // The valve, its levers with a pin, and the gauge.
    { lathe: [[0.0175, 0.444], [0.0185, 0.447], [0.0185, 0.456], [0.0145, 0.46], [0.0145, 0.484], [0.011, 0.488], [0, 0.488]], round: 0.0008, material: "brass" },
    { outline: [[-0.018, 0.47], [0.03, 0.47], [0.095, 0.486], [0.094, 0.492], [0.03, 0.482], [-0.018, 0.49]], depth: 0.024, round: 0.002, corners: 0.002, material: black },
    { outline: [[-0.018, 0.492], [0.0, 0.5], [0.04, 0.518], [0.098, 0.531], [0.099, 0.5375], [0.038, 0.528], [-0.012, 0.513], [-0.02, 0.503]], depth: 0.024, round: 0.002, corners: 0.002, material: black },
    each([-1, 1], z => ({ box: [0.022, 0.034, 0.002], round: 0.0008, at: [-0.002, 0.476, z * 0.013], material: "steel" })),
    { cylinder: [0.0028, 0.032], at: [-0.002, 0.501, 0.016], turn: [0, -90, 0], material: "steel" },
    { ring: [0.0115, 0.0011], at: [0.018, 0.488, -0.0165], turn: [0, 90, 0], material: "steel" },
    { cylinder: [0.0014, 0.034], at: [0.012, 0.497, 0.016], turn: [0, -90, 0], material: "steel" },
    { parts: [
      { lathe: [[0.0115, 0], [0.0125, 0.001], [0.0125, 0.0085], [0.0108, 0.0095], [0.0108, 0.0075], [0, 0.0075]], round: 0.0005, material: "steel" },
      { cylinder: [0.0107, 0.0006], at: [0, 0.0074, 0], material: { of: "paper", color: "#e8e6df" } },
      { box: [0.0125, 0.0003, 0.0026], at: [0, 0.008, 0.0055], material: { color: "#2f8a3a" } },
      { box: [0.0009, 0.0004, 0.0085], at: [0, 0.0081, 0.0025], material: { color: "#141414" } },
    ], at: [0, 0.4705, -0.0135], turn: [0, -90, 0] },
    // The hose with its horn hangs down on the right, held by a clip.
    { tube: [[-0.012, 0.472, 0], [-0.045, 0.474, 0], [-0.084, 0.45, 0], [-0.0945, 0.38, 0], [-0.0925, 0.28, 0]], radius: 0.0085, material: "rubber" },
    { parts: [{ lathe: [[0.01, 0], [0.0105, -0.012], [0.0095, -0.02], [0.012, -0.05], [0.0165, -0.105], [0.0172, -0.11], [0.0155, -0.11], [0.011, -0.05], [0.004, -0.02], [0, -0.02]].map(([r, y]) => [r!, y! + 0.11] as const).reverse(), round: 0.0006, material: black }], at: [-0.0925, 0.178, 0], turn: [0, 0, 0] },
    { box: [0.024, 0.01, 0.026], round: 0.003, at: [-0.084, 0.25, 0], material: black },
  ],
})
