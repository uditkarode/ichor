import { each, model } from "ichor"

export default model({
  size: [0.05, 0.022, 0.33],
  hold: { grip: "blade", at: [0.008, 0.0095, 0.1], thick: 0.02 },
  weight: 0.2,
  made_of: "metal",
  stands: "floor",
  body: "thin",
  words: "knife, chef knife, butcher knife, sharp knife",
  parts: [
    // It lies on its side with the point to the front.
    { parts: [
      { outline: [[0.0205, 0.036], [0.0205, -0.05], [0.017, -0.105], [0.0095, -0.145], [0, -0.165], [-0.0095, -0.138], [-0.0165, -0.1], [-0.0215, -0.04], [-0.0235, 0.012], [-0.0235, 0.03], [-0.012, 0.031]], depth: 0.0022, round: 0.0009, corners: 0.0005, material: { color: "#b9bbbd", rough: 0.18, metal: true } },
      { box: [0.024, 0.014, 0.0145], round: 0.0035, at: [0.0085, 0.03, 0], grain: "x", material: "steel" },
      { outline: [[-0.0035, 0.043], [0.0205, 0.043], [0.0195, 0.075], [0.0185, 0.11], [0.0215, 0.145], [0.019, 0.163], [-0.002, 0.165], [-0.0065, 0.155], [-0.0035, 0.13], [-0.0055, 0.09]], depth: 0.0185, round: 0.006, corners: 0.004, material: { of: "walnut", color: "#33241a" } },
      each([0.062, 0.1, 0.138], y => ({ cylinder: [0.0034, 0.019], round: 0.0006, at: [0.0075, y, 0.0095], turn: [0, -90, 0], material: "brass" })),
    ], at: [0, 0.0095, 0], turn: [0, 90, 0] },
  ],
})
