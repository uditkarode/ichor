import { model } from "ichor"

export default model({
  size: [0.07, 0.17, 0.07],
  parts: [
    { cylinder: [0.032, 0.035], material: "brass" },
    { cylinder: [0.026, 0.1], at: [0, 0.035, 0], material: { color: "#e8e0cc", rough: 0.3 } },
    { cylinder: [0.028, 0.02], at: [0, 0.075, 0], material: { color: "#d0281c", rough: 0.4 } },
    { cylinder: [0.032, 0.035], at: [0, 0.135, 0], material: "brass" },
  ],
})
