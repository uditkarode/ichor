import { model } from "ichor"

export default model({
  size: [1.1, 2.3, 1.1],
  made_of: "metal",
  parts: [
    { cylinder: [0.5, 1.7], at: [0, 0.15, 0], material: { color: "#4a3a30", metal: true, rough: 0.8 } },
    { cylinder: [0.55, 0.15], material: "iron" },
    { cylinder: [0.54, 0.06], at: [0, 0.7, 0], material: "iron" },
    { cylinder: [0.54, 0.06], at: [0, 1.5, 0], material: "iron" },
    { cylinder: [0.12, 0.45], at: [0, 1.85, 0], material: "iron" },
    { box: [0.4, 0.35, 0.08], at: [0, 0.3, -0.5], material: "iron" },
    { box: [0.26, 0.03, 0.02], at: [0, 0.4, -0.545], material: { color: "#ff5a1c", glow: 300 } },
    { box: [0.26, 0.03, 0.02], at: [0, 0.48, -0.545], material: { color: "#ff5a1c", glow: 300 } },
  ],
})
