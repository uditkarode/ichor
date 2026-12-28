import { model } from "ichor"

const gold = { of: "brass", color: "#b58a3c", rough: 0.35 } as const

/** A painted head on a small wooden panel. */
export default model({
  size: [0.44, 0.56, 0.05],
  parts: [
    { box: [0.44, 0.56, 0.04], round: 0.01, at: [0, 0, 0.005], material: gold },
    { box: [0.34, 0.46, 0.006], round: 0.002, at: [0, 0.05, -0.017], material: { color: "#22313a", rough: 0.5 } },
    { outline: [[-0.13, 0.05], [0.13, 0.05], [0.1, 0.18], [0.04, 0.22], [-0.04, 0.22], [-0.1, 0.18]], depth: 0.003, corners: 0.03, at: [0, 0, -0.021], material: { color: "#8c2f2b", rough: 0.55 } },
    { ball: [0.13, 0.17, 0.006], at: [0, 0.2, -0.022], material: { color: "#d9ad8a", rough: 0.55 } },
    { outline: [[-0.075, 0.25], [-0.08, 0.36], [0, 0.41], [0.08, 0.36], [0.075, 0.25], [0.05, 0.33], [-0.05, 0.33]], depth: 0.003, corners: 0.02, at: [0, 0, -0.026], material: { color: "#3a2418", rough: 0.5 } },
  ],
})
