import { model } from "ichor"

const ENAMEL = { color: "#26382f", rough: 0.35 } as const

export default model({
  size: [0.44, 0.5, 0.44],
  parts: [
    { cylinder: [0.17, 0.02], at: [0, 0, 0], material: { color: "#ffdcae", rough: 0.5, glow: 45000 } },
    { cylinder: [0.22, 0.05], at: [0, 0.02, 0], material: ENAMEL },
    { cylinder: [0.17, 0.05], at: [0, 0.07, 0], material: ENAMEL },
    { cylinder: [0.1, 0.05], at: [0, 0.12, 0], material: ENAMEL },
    { cylinder: [0.008, 0.31], at: [0, 0.17, 0], material: "brass" },
    { cylinder: [0.05, 0.02], at: [0, 0.48, 0], material: "brass" },
  ],
})
