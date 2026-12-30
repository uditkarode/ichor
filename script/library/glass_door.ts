import { each, model } from "ichor"

const [w, h, d] = [0.92, 2.1, 0.045]
const frame = { of: "steel", color: "#3a3b3d", rough: 0.36 } as const

export default model({
  size: [w, h, d],
  hinge: "left",
  weight: 40,
  made_of: "glass",
  stands: "floor",
  handle: [-0.4, 1.1, -0.075],
  words: "shop door, glazed door, office door, shop entrance",
  parts: [
    {
      outline: [[-w / 2, 0], [w / 2, 0], [w / 2, h], [-w / 2, h]], holes: [[[-w / 2 + 0.075, 0.18], [w / 2 - 0.075, 0.18], [w / 2 - 0.075, h - 0.08], [-w / 2 + 0.075, h - 0.08]]],
      depth: d, round: 0.002, material: frame,
    },
    { box: [w - 0.14, h - 0.25, 0.008], round: 0.0005, at: [0, 0.175, 0], material: "glass" },
    // Rubber that holds the pane.
    each([-1, 1], s => ({
      outline: [[-w / 2 + 0.074, 0.179], [w / 2 - 0.074, 0.179], [w / 2 - 0.074, h - 0.079], [-w / 2 + 0.074, h - 0.079]],
      holes: [[[-w / 2 + 0.082, 0.187], [w / 2 - 0.082, 0.187], [w / 2 - 0.082, h - 0.087], [-w / 2 + 0.082, h - 0.087]]],
      depth: 0.008, round: 0.002, at: [0, 0, s * 0.008], material: "rubber",
    })),
    each([-1, 1], s => [
      { tube: [[-0.4, 0.8, s * 0.075], [-0.4, 1.45, s * 0.075]], radius: 0.0135, material: "steel" },
      each([0.88, 1.37], y => [
        { cylinder: [0.008, 0.055], at: [-0.4, y, s * 0.02], turn: [0, s * 90, 0], material: "steel" },
        { lathe: [[0.015, 0], [0.015, 0.003], [0.009, 0.005]], at: [-0.4, y, s * d / 2], turn: [0, s * 90, 0], material: "steel" },
      ]),
      { lathe: [[0.016, 0], [0.016, 0.005], [0.013, 0.008], [0, 0.008]], at: [-0.422, 0.62, s * d / 2], turn: [0, s * 90, 0], material: "steel" },
      { box: [0.0025, 0.011, 0.001], at: [-0.422, 0.6145, s * (d / 2 + 0.0082)], material: { color: "#0a0a0a" } },
    ]),
    // The pivots at the hinge.
    each([0, h - 0.012], y => ({ cylinder: [0.02, 0.012], at: [w / 2 - 0.04, y, 0], material: "steel" })),
  ],
})
