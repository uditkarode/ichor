import { each, model } from "ichor"

/** A board on the wall with three hooks of brass. */
export default model({
  size: [0.9, 0.16, 0.11],
  made_of: "wood",
  parts: [
    { box: [0.9, 0.09, 0.02], round: 0.004, at: [0, 0.05, 0.045], material: "walnut" },
    each([-0.32, 0, 0.32], x => ({
      at: [x, 0, 0],
      parts: [
        { cylinder: [0.019, 0.006], at: [0, 0.095, 0.035], turn: [0, 90, 0], round: 0.001, material: "brass" },
        { tube: [[0, 0.1, 0.035], [0, 0.095, 0], [0, 0.075, -0.024], [0, 0.082, -0.046], [0, 0.112, -0.052]], radius: [0.0068, 0.0062, 0.0058, 0.0054, 0.0052], material: "brass" },
        { ball: 0.0085, at: [0, 0.107, -0.052], material: "brass" },
        { tube: [[0, 0.092, 0.03], [0, 0.05, 0.014], [0, 0.026, -0.012], [0, 0.034, -0.03]], radius: [0.006, 0.0056, 0.0052, 0.005], material: "brass" },
        { ball: 0.0075, at: [0, 0.029, -0.031], material: "brass" },
      ],
    })),
  ],
})
