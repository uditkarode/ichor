import { model } from "ichor"

const steel = { color: "#8c8e90", rough: 0.3, metal: true } as const

export default model({
  size: [0.13, 0.036, 0.33],
  hold: { grip: "around", at: [0.01, 0.0155, -0.1], thumb: "back", thick: 0.028 },
  weight: 0.6,
  made_of: "metal",
  stands: "floor",
  body: "thin",
  words: "claw hammer",
  parts: [
    // It lies on its side: the handle to the front, the face of the head to the left, the claw to the right.
    { parts: [
      { lathe: [[0.0125, 0], [0.0165, 0.004], [0.017, 0.02], [0.0145, 0.05], [0.0135, 0.1], [0.0125, 0.14], [0.0095, 0.17], [0.0095, 0.28], [0.0105, 0.31]], round: 0.002, oval: 0.72, material: { of: "oak", color: "#a87a45" } },
      { lathe: [[0.0172, 0.0035], [0.0176, 0.02], [0.0152, 0.05], [0.0142, 0.1], [0.0132, 0.135], [0.0122, 0.136]], oval: 0.74, round: 0.001, material: { of: "rubber", color: "#7c1d17", rough: 0.6 } },
      { box: [0.03, 0.034, 0.026], round: 0.005, at: [0, 0.292, 0], material: steel },
      { parts: [{ lathe: [[0.0105, 0], [0.0095, 0.012], [0.0135, 0.018], [0.0152, 0.021], [0.0152, 0.036], [0.0138, 0.038], [0, 0.0386]], round: 0.0012, material: steel }], at: [0.0135, 0.309, 0], turn: [0, 0, -90] },
      // Two claws that part and bend down.
      { tube: [[-0.012, 0.311, 0.0045], [-0.036, 0.313, 0.006], [-0.056, 0.304, 0.0085], [-0.072, 0.283, 0.0115]], radius: [0.0115, 0.0095, 0.0075, 0.0052], flat: 0.62, material: steel },
      { tube: [[-0.012, 0.311, -0.0045], [-0.036, 0.313, -0.006], [-0.056, 0.304, -0.0085], [-0.072, 0.283, -0.0115]], radius: [0.0115, 0.0095, 0.0075, 0.0052], flat: 0.62, material: steel },
    ], at: [0.01, 0.0155, -0.165], turn: [0, 90, 0] },
  ],
})
