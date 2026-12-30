import { model } from "ichor"

export default model({
  size: [0.42, 0.035, 0.05],
  hold: { grip: "around", thumb: "left", thick: 0.026 },
  parts: [
    { tube: [[-0.2, 0.017, 0.004], [-0.06, 0.017, -0.006], [0.08, 0.017, 0.006], [0.2, 0.017, -0.002]], radius: [0.012, 0.014, 0.013, 0.01], material: "oak" },
    { tube: [[0.05, 0.017, 0.004], [0.09, 0.022, 0.022]], radius: [0.008, 0.005], material: "oak" },
  ],
})
