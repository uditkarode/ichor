import { model } from "ichor"

export default model({
  size: [0.9, 0.08, 0.16],
  parts: [
    { box: [0.9, 0.04, 0.16], at: [0, 0.04, 0], material: "steel" },
    { box: [0.84, 0.04, 0.08], material: { color: "#f4f0dc", glow: 9000 } },
  ],
})
