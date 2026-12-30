import { each, model } from "ichor"

const [w, h, d] = [2, 1.1, 0.12]
const wood = { of: "pine", color: "#a58a67" } as const

export default model({
  size: [w, h, d],
  weight: 22,
  made_of: "wood",
  stands: "floor",
  joins: true,
  words: "picket fence, wooden fence, garden fence, yard fence, barrier",
  parts: [
    // Posts at both ends, so that fences stand side by side, two rails, and boards with points that differ a little.
    each([-1, 1], x => [
      { box: [0.09, h - 0.05, 0.09], round: 0.006, at: [x * (w / 2 - 0.045), 0, 0.012], material: wood },
      { outline: [[-0.053, 0], [0.053, 0], [0.053, 0.018], [0, 0.05], [-0.053, 0.018]], depth: 0.106, round: 0.003, corners: 0.003, at: [x * (w / 2 - 0.053), h - 0.05, 0.007], grain: "x", material: wood },
    ]),
    each([0.24, 0.76], y => ({ box: [w - 0.16, 0.08, 0.032], round: 0.004, at: [0, y, 0.016], grain: "x", material: wood })),
    each(13, i => {
      const [x, lean, up] = [(i - 6) * 0.1385, Math.sin(i * 7.3) * 0.5, Math.sin(i * 3.1) * 0.006]
      return [
        { parts: [{ outline: [[-0.046, 0.045], [0.046, 0.045], [0.046, 0.93], [0, 0.99], [-0.046, 0.93]], depth: 0.019, corners: 0.003, round: 0.0025, material: wood }], at: [x, up, -0.011], turn: [0, 0, lean] },
        each([0.28, 0.8], y => each([-1, 1], s => ({ lathe: [[0.0035, 0], [0.003, 0.0012], [0, 0.0016]], at: [x + s * 0.02, y, -0.0204], turn: [0, -90, 0], material: "iron" }))),
      ]
    }),
  ],
})
