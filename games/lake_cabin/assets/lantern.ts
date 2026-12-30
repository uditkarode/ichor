import { model } from "ichor"

export default model({
  size: [0.14, 0.26, 0.14],
  weight: 0.9,
  made_of: "metal",
  hold: { grip: "handle", at: [0, 0.25, 0], thumb: "left", thick: 0.01, raised: true },
  parts: [
    { cylinder: [0.07, 0.05], material: { color: "#7a2018", metal: true, rough: 0.5 } },
    { cylinder: [0.035, 0.1], at: [0, 0.06, 0], material: { color: "#ffd08a", glow: 9000 } },
    { cylinder: [0.055, 0.02], at: [0, 0.18, 0], material: { color: "#7a2018", metal: true, rough: 0.5 } },
    { box: [0.008, 0.13, 0.008], at: [0.055, 0.05, 0], material: "iron" },
    { box: [0.008, 0.13, 0.008], at: [-0.055, 0.05, 0], material: "iron" },
    { box: [0.1, 0.01, 0.01], at: [0, 0.245, 0], material: "iron" },
    { box: [0.01, 0.05, 0.01], at: [0.045, 0.2, 0], material: "iron" },
    { box: [0.01, 0.05, 0.01], at: [-0.045, 0.2, 0], material: "iron" },
  ],
})
