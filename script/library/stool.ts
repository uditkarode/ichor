import { each, model } from "ichor"

export default model({
  size: [0.38, 0.65, 0.38],
  hold: { grip: "two_hands", at: [0, 0.63, 0] },
  weight: 4.5,
  made_of: "wood",
  stands: "floor",
  seat: [0, 0.65, 0],
  words: "bar stool, wooden stool",
  parts: [
    { lathe: [[0.15, 0.612], [0.166, 0.62], [0.17, 0.636], [0.163, 0.648], [0.13, 0.65], [0.09, 0.645], [0, 0.643]], round: 0.004, material: "walnut" },
    each([45, 135, 225, 315], a => ({ parts: [{ tube: [[0, 0, -0.205], [0, 0.35, -0.155], [0, 0.625, -0.112]], radius: [0.0135, 0.018, 0.0145], material: "walnut" }], turn: [a, 0, 0] })),
    { ring: [0.171, 0.0075], at: [0, 0.225, 0], material: "steel" },
    each(4, i => ({ parts: [{ tube: [[-0.107, 0.43, -0.102], [0.107, 0.43, -0.102]], radius: 0.009, material: "walnut" }], turn: [i * 90, 0, 0] })),
  ],
})
