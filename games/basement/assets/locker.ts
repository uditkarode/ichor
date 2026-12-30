import { model } from "ichor"

const paint = { color: "#4d5f5a", metal: true, rough: 0.6 } as const

export default model({
  size: [0.6, 1.85, 0.45],
  made_of: "metal",
  top: 1.12,
  parts: [
    { box: [0.6, 1.85, 0.02], at: [0, 0, 0.215], material: paint },
    { box: [0.02, 1.85, 0.45], at: [-0.29, 0, 0], material: paint },
    { box: [0.02, 1.85, 0.45], at: [0.29, 0, 0], material: paint },
    { box: [0.6, 0.06, 0.45], material: paint },
    { box: [0.6, 0.02, 0.45], at: [0, 1.83, 0], material: paint },
    { box: [0.56, 0.02, 0.4], at: [0, 1.1, 0], material: paint },
  ],
})
