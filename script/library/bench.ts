import { each, model } from "ichor"

const [w, h, d] = [1.6, 0.84, 0.62]
const iron = { of: "iron", color: "#1f2624", rough: 0.42 } as const
const wood = { of: "oak", color: "#8a5e36" } as const

export default model({
  size: [w, h, d],
  top: 0.44,
  weight: 30,
  made_of: "wood",
  stands: "floor",
  seat: [0, 0.44, 0],
  words: "park bench, wooden bench, garden bench",
  parts: [
    // Two sides of cast iron, and slats that follow the curve of the seat and the back.
    each([-1, 1], x => ({ parts: [
      { tube: [[0, 0.02, -0.25], [0, 0.18, -0.215], [0, 0.36, -0.235], [0, 0.415, -0.2], [0, 0.395, 0], [0, 0.405, 0.12], [0, 0.5, 0.175], [0, 0.81, 0.27]], radius: 0.017, flat: 0.75, material: iron },
      { tube: [[0, 0.4, 0.09], [0, 0.25, 0.13], [0, 0.12, 0.21], [0, 0.02, 0.275]], radius: 0.017, flat: 0.75, material: iron },
      { tube: [[0, 0.2, -0.215], [0, 0.245, -0.08], [0, 0.22, 0.05], [0, 0.18, 0.165]], radius: 0.0115, flat: 0.75, material: iron },
      { tube: [[0, 0.405, -0.215], [0, 0.55, -0.235], [0, 0.625, -0.2], [0, 0.635, -0.05], [0, 0.62, 0.1], [0, 0.6, 0.205]], radius: [0.013, 0.013, 0.017, 0.02, 0.016, 0.013], flat: 0.75, material: iron },
      each([-0.25, 0.275], z => ({ outline: [[-0.032, -0.045], [0.032, -0.045], [0.032, 0.045], [-0.032, 0.045]], depth: 0.02, corners: 0.012, round: 0.004, at: [0, 0.01, z], turn: [0, 90, 0], material: iron })),
    ], at: [x * 0.68, 0, 0] })),
    each([[0.43, -0.215, -6], [0.425, -0.14, 3], [0.4185, -0.065, 4], [0.414, 0.01, 1], [0.418, 0.085, -6]] as const, ([y, z, lean]) => ({ parts: [{ box: [w, 0.026, 0.062], round: 0.007, at: [0, -0.013, 0], grain: "x", material: wood }], at: [0, y, z], turn: [0, lean, 0] })),
    each([[0.545, 0.163, 17], [0.635, 0.19, 17], [0.725, 0.2175, 17], [0.8, 0.24, 17]] as const, ([y, z, lean]) => ({ parts: [{ box: [w, 0.066, 0.026], round: 0.007, at: [0, -0.033, 0], grain: "x", material: wood }], at: [0, y, z], turn: [0, lean, 0] })),
    each([-1, 1], x => each([[0.4435, -0.215], [0.4385, -0.14], [0.432, -0.065], [0.427, 0.01], [0.431, 0.085]] as const, ([y, z]) => ({ lathe: [[0.008, 0], [0.0068, 0.0022], [0, 0.0034]], at: [x * 0.68, y - 0.0008, z], material: "steel" }))),
  ],
})
