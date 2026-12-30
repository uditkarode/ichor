import { each, model } from "ichor"

const [w, h, d] = [0.77, 0.56, 0.3]
const paint = { color: "#7d8583", rough: 0.42 } as const
const dark = { of: "plastic", color: "#1b1d1f", rough: 0.45 } as const
/** The middle of the box. The open door is to its left. */
const x0 = -0.182

export default model({
  size: [w, h, d],
  weight: 10,
  made_of: "metal",
  stands: "wall",
  words: "fusebox, breaker, switchboard, electric box, power box, electrical box",
  parts: [
    // The box on the wall, open to the front.
    { outline: [[-0.2, 0.02], [0.2, 0.02], [0.2, 0.53], [-0.2, 0.53]], holes: [[[-0.194, 0.026], [0.194, 0.026], [0.194, 0.524], [-0.194, 0.524]]], depth: 0.11, corners: 0.004, round: 0.0012, at: [x0, 0, d / 2 - 0.055], material: paint },
    { box: [0.392, 0.502, 0.004], at: [x0, 0.024, d / 2 - 0.002], material: paint },
    { outline: [[-0.186, 0.034], [0.186, 0.034], [0.186, 0.516], [-0.186, 0.516]], holes: [[[-0.14, 0.1], [0.14, 0.1], [0.14, 0.31], [-0.14, 0.31]]], depth: 0.003, corners: 0.004, round: 0.0008, at: [x0, 0, d / 2 - 0.056], material: { color: "#a9adab", rough: 0.4 } },
    // Two rows of breakers, one of which is off.
    each(2, r => each(8, i => ({ parts: [
      { box: [0.0335, 0.09, 0.03], round: 0.002, at: [0, 0, 0.002], material: dark },
      { box: [0.0225, 0.042, 0.004], round: 0.001, at: [0, 0.024, -0.0142], material: { color: "#050505", rough: 0.8 } },
      { box: [0.0135, 0.013, 0.02], round: 0.002, at: [0, r === 1 && i === 5 ? 0.028 : 0.046, -0.018], turn: [0, r === 1 && i === 5 ? 18 : -18, 0], material: { of: "plastic", color: r === 1 && i === 5 ? "#a3281c" : "#c9c8c0", rough: 0.4 } },
      { text: `${(1 - r) * 8 + i + 1}`, height: 0.0068, at: [0, 0.076, -0.013], material: { color: "#d9d7cc", rough: 0.6 } },
    ], at: [x0 + 0.1208 - i * 0.0345, 0.108 + r * 0.1, d / 2 - 0.058] }))),
    // The main switch, a lamp and a label above them.
    { parts: [
      { box: [0.09, 0.12, 0.03], round: 0.004, material: dark },
      { box: [0.034, 0.075, 0.006], round: 0.001, at: [0, 0.022, -0.0145], material: { color: "#050505", rough: 0.8 } },
      { box: [0.026, 0.026, 0.042], round: 0.004, at: [0, 0.066, -0.026], turn: [0, -14, 0], material: { of: "plastic", color: "#a3281c", rough: 0.35 } },
      { text: "I", height: 0.011, at: [0.031, 0.083, -0.015], material: { color: "#d9d7cc" } },
      { text: "O", height: 0.011, at: [0.031, 0.026, -0.015], material: { color: "#d9d7cc" } },
    ], at: [x0 + 0.09, 0.352, d / 2 - 0.058] },
    { box: [0.14, 0.046, 0.001], at: [x0 - 0.065, 0.424, d / 2 - 0.058], material: { color: "#d9a514", rough: 0.5 } },
    { text: "415 V", height: 0.021, at: [x0 - 0.065, 0.4365, d / 2 - 0.0584], material: { color: "#121314", rough: 0.5 } },
    { lathe: [[0.0085, 0], [0.0085, 0.003], [0.0065, 0.004], [0.0065, 0.007], [0.004, 0.0095], [0, 0.0105]], at: [x0 - 0.065, 0.386, d / 2 - 0.0575], turn: [0, -90, 0], material: { color: "#54ff7a", rough: 0.2, glow: 2600 } },
    // Pipes with wires above and below.
    each([-0.12, -0.04], x => [
      { cylinder: [0.0125, 0.036], at: [x0 + x, 0.524, d / 2 - 0.05], material: "steel" },
      { lathe: [[0.019, 0], [0.019, 0.007], [0.0125, 0.0085]], round: 0.001, at: [x0 + x, 0.529, d / 2 - 0.05], material: "steel" },
    ]),
    { cylinder: [0.0165, 0.028], at: [x0 + 0.1, 0, d / 2 - 0.05], material: "steel" },
    { lathe: [[0.024, 0], [0.024, 0.008], [0, 0.008]], round: 0.001, at: [x0 + 0.1, 0.0125, d / 2 - 0.05], material: "steel" },
    // The door stands open on its hinges.
    { parts: [
      { outline: [[-0.4, 0.022], [0, 0.022], [0, 0.528], [-0.4, 0.528]], depth: 0.003, corners: 0.004, round: 0.0008, material: paint },
      { outline: [[-0.396, 0.026], [-0.004, 0.026], [-0.004, 0.524], [-0.396, 0.524]], holes: [[[-0.392, 0.03], [-0.008, 0.03], [-0.008, 0.52], [-0.392, 0.52]]], depth: 0.014, corners: 0.003, round: 0.0008, at: [0, 0, 0.007], material: paint },
      { box: [0.2, 0.25, 0.0008], at: [-0.2, 0.18, 0.0019], material: { of: "paper", color: "#ddd8c8" } },
      each(9, i => ({ box: [0.17, 0.0016, 0.0004], at: [-0.2, 0.2 + i * 0.024, 0.0025], material: { color: "#50565c" } })),
      { parts: [{ lathe: [[0.012, 0], [0.012, 0.004], [0.007, 0.006], [0.007, 0.011], [0, 0.0115]], round: 0.0008, material: "steel" }, { box: [0.034, 0.006, 0.009], round: 0.002, at: [0, 0.0105, 0], turn: [90, 0, 0], material: dark }], at: [-0.372, 0.275, -0.0014], turn: [0, -90, 0] },
    ], at: [x0 + 0.2, 0, d / 2 - 0.112], turn: [155, 0, 0] },
    each([0.09, 0.46], y => ({ cylinder: [0.005, 0.05], round: 0.001, at: [x0 + 0.203, y - 0.025, d / 2 - 0.112], material: "steel" })),
  ],
})
