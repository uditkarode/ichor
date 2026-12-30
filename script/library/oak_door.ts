import { each, model } from "ichor"

const [w, h, d] = [0.9, 2.05, 0.045]
/** The panels, by their middle and their size. */
const panels = [[-0.185, 1.42, 0.25, 0.94], [0.185, 1.42, 0.25, 0.94], [-0.185, 0.5, 0.25, 0.54], [0.185, 0.5, 0.25, 0.54]] as const

export default model({
  size: [w, h, d],
  hinge: "left",
  weight: 30,
  made_of: "wood",
  stands: "floor",
  handle: [-0.33, 1.05, -0.067],
  words: "door, wooden door, panel door, room door, front door",
  parts: [
    {
      outline: [[-w / 2, 0], [w / 2, 0], [w / 2, h], [-w / 2, h]],
      holes: panels.map(([x, y, a, b]) => [[x - a / 2, y - b / 2], [x + a / 2, y - b / 2], [x + a / 2, y + b / 2], [x - a / 2, y + b / 2]] as const),
      depth: d, round: 0.003, material: "oak",
    },
    each(panels, ([x, y, a, b]) => [
      { box: [a + 0.01, b + 0.01, 0.012], at: [x, y - b / 2 - 0.005, 0], material: "oak" },
      { box: [a - 0.05, b - 0.05, 0.026], round: 0.007, at: [x, y - b / 2 + 0.025, 0], material: "oak" },
    ]),
    // A handle and a lock on both sides.
    each([0, 180], side => ({
      turn: [side, 0, 0],
      parts: [{
        at: [side ? 0.385 : -0.385, 0, -d / 2],
        parts: [
          { outline: [[-0.02, 0.9], [0.02, 0.9], [0.02, 1.1], [-0.02, 1.1]], holes: [[[-0.0035, 0.93], [0.0035, 0.93], [0.0035, 0.945], [0.006, 0.952], [0, 0.96], [-0.006, 0.952], [-0.0035, 0.945]]], corners: 0.019, depth: 0.004, round: 0.0015, at: [0, 0, -0.002], material: "brass" },
          { box: [0.01, 0.03, 0.001], at: [0, 0.93, -0.0006], material: { color: "#080808" } },
          { lathe: [[0.014, 0], [0.012, 0.006], [0.009, 0.01], [0.009, 0.03]], at: [0, 1.05, -0.003], turn: [0, -90, 0], material: "brass" },
          { tube: [[0, 1.05, -0.026], [0, 1.05, -0.046], [side ? -0.04 : 0.04, 1.052, -0.046], [side ? -0.115 : 0.115, 1.046, -0.044]], radius: [0.009, 0.009, 0.0085, 0.0075], bend: 0.014, material: "brass" },
        ],
      }],
    })),
    each([0.22, 1.02, 1.82], y => ({ cylinder: [0.007, 0.09], round: 0.002, at: [w / 2 + 0.001, y - 0.045, -d / 2 - 0.003], material: "brass" })),
  ],
})
