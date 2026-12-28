import { model } from "ichor"

export default model({
  size: [0.32, 0.42, 0.4],
  parts: [
    { box: [0.28, 0.38, 0.36], round: 0.12, at: [0, 0.03, 0], material: { color: "#b3a37f", of: "cloth", rough: 1 } },
    { cylinder: [0.11, 0.07], material: { color: "#4a3a26", rough: 1 } },
    { ball: 0.026, at: [-0.055, 0.19, -0.165], material: { color: "#050404", rough: 1 } },
    { ball: 0.026, at: [0.055, 0.2, -0.165], material: { color: "#050404", rough: 1 } },
    { box: [0.09, 0.012, 0.02], at: [0.005, 0.12, -0.172], turn: [0, 0, 6], material: { color: "#1a0d08", rough: 1 } },
  ],
})
