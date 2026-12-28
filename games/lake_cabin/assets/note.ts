import { model } from "ichor"

export default model({
  size: [0.15, 0.004, 0.21],
  parts: [
    { box: [0.15, 0.002, 0.21], material: { color: "#e9e1c8", rough: 0.9 } },
    { box: [0.1, 0.0005, 0.004], at: [0, 0.002, -0.05], material: { color: "#33363f" } },
    { box: [0.1, 0.0005, 0.004], at: [0, 0.002, -0.02], material: { color: "#33363f" } },
    { box: [0.07, 0.0005, 0.004], at: [-0.015, 0.002, 0.01], material: { color: "#33363f" } },
  ],
})
