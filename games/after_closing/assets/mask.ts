import { each, model } from "ichor"

const gold = { of: "brass", color: "#d9a441", rough: 0.25 } as const
const blue = { of: "plastic", color: "#1f4f8a", rough: 0.3 } as const

export default model({
  size: [0.36, 0.46, 0.26],
  parts: [
    { box: [0.18, 0.03, 0.16], round: 0.005, material: "walnut" },
    { cylinder: [0.014, 0.1], at: [0, 0.03, 0], material: "steel" },
    { ball: [0.26, 0.34, 0.22], at: [0, 0.1, 0], material: gold },
    each([-1, 1], side => ({ box: [0.05, 0.3, 0.1], round: 0.012, at: [side * 0.145, 0.1, 0.02], turn: [0, 0, side * 7], material: blue })),
    each(5, i => ({ box: [0.3 - i * 0.012, 0.012, 0.05], round: 0.004, at: [0, 0.37 + i * 0.016, 0.02 - i * 0.012], material: i % 2 ? gold : blue })),
    each([-1, 1], side => ({ ball: [0.055, 0.026, 0.02], at: [side * 0.052, 0.275, -0.103], material: { color: "#0e0f12", rough: 0.2 } })),
    { ball: [0.03, 0.08, 0.05], at: [0, 0.21, -0.105], material: gold },
  ],
})
