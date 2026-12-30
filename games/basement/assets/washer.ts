import { model } from "ichor"

export default model({
  size: [0.62, 0.88, 0.62],
  made_of: "metal",
  parts: [
    { box: [0.62, 0.88, 0.6], at: [0, 0, 0.01], round: 0.015, material: { color: "#b9b4a4", rough: 0.5 } },
    { box: [0.56, 0.12, 0.01], at: [0, 0.72, -0.295], material: { color: "#8f8a7c", rough: 0.5 } },
    { cylinder: [0.2, 0.03], at: [0, 0.4, -0.28], turn: [0, 90, 0], material: "steel" },
    { cylinder: [0.16, 0.035], at: [0, 0.4, -0.28], turn: [0, 90, 0], material: { color: "#0c0e10", rough: 0.15 } },
  ],
})
