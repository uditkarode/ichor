import { model } from "ichor"

const paint = { color: "#1d3550", rough: 0.4 } as const
const steel = { color: "#8c8f91", rough: 0.32, metal: true } as const

export default model({
  size: [0.092, 0.03, 0.62],
  hold: { grip: "blade", at: [0.036, 0.0155, 0.15], thick: 0.02 },
  weight: 2.2,
  made_of: "metal",
  stands: "floor",
  body: "thin",
  words: "pry bar, jimmy, iron bar",
  parts: [
    // It lies on its side: a hook at the back, a flat chisel at the front, and worn ends without paint.
    { parts: [
      { tube: [[-0.034, 0.235, 0], [-0.038, 0.262, 0], [-0.03, 0.29, 0], [-0.004, 0.301, 0], [0.022, 0.29, 0], [0.032, 0.262, 0], [0.033, 0.2, 0], [0.033, -0.2, 0], [0.031, -0.235, 0]], radius: [0.0092, 0.0098, 0.0098, 0.0098, 0.0098, 0.0098, 0.0098, 0.0098, 0.0098], material: paint },
      { tube: [[-0.0342, 0.238, 0.0], [-0.0315, 0.217, 0.0045], [-0.0275, 0.186, 0.0075]], radius: [0.0095, 0.0105, 0.0088], flat: 0.42, material: steel },
      { tube: [[-0.0342, 0.238, -0.0], [-0.0315, 0.217, -0.0045], [-0.0275, 0.186, -0.0075]], radius: [0.0095, 0.0105, 0.0088], flat: 0.42, material: steel },
      { tube: [[0.0312, -0.23, 0], [0.028, -0.262, 0], [0.018, -0.29, 0], [0.01, -0.308, 0]], radius: [0.0098, 0.0085, 0.0052, 0.0016], material: steel },
      { tube: [[0.0312, -0.24, 0], [0.028, -0.264, 0], [0.018, -0.29, 0], [0.0105, -0.307, 0]], radius: [0.0098, 0.0128, 0.0145, 0.0145], flat: 0.16, material: steel },
    ], at: [0.003, 0.0155, 0], turn: [0, 90, 0] },
  ],
})
