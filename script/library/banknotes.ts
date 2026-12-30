import { each, model } from "ichor"

const [w, h, d] = [0.16, 0.038, 0.075]
const paper = { of: "paper", color: "#a9b594" } as const
const ink = { color: "#37503a", rough: 0.8 } as const

export default model({
  size: [w, h, d],
  hold: { grip: "flat", thumb: "back", palm: "bottom" },
  weight: 0.1,
  made_of: "fabric",
  stands: "floor",
  body: "thin",
  words: "money, cash, stack of money, bills, bundle of cash, dollars, loot",
  parts: [
    // Three bundles that do not lie quite on each other, each with a band of paper around it.
    each([[0, 0, 0], [0.002, 0.0125, 3.5], [-0.001, 0.025, -2.5]] as const, ([x, y, a]) => ({
      parts: [
        { box: [0.152, 0.0118, 0.066], round: 0.0006, swell: 0.0004, at: [0, 0, 0], material: paper },
        each(6, i => ({ box: [0.1524, 0.0002, 0.0664], at: [0, 0.0012 + i * 0.0018, 0], material: { of: "paper", color: "#6f7a62" } })),
        { box: [0.03, 0.0128, 0.0668], round: 0.0006, swell: 0.0004, at: [0, -0.0004, 0], material: { of: "paper", color: "#e3dcc6" } },
        { parts: [
          { outline: [[-0.0745, -0.0315], [0.0745, -0.0315], [0.0745, 0.0315], [-0.0745, 0.0315]], holes: [[[-0.0725, -0.0295], [0.0725, -0.0295], [0.0725, 0.0295], [-0.0725, 0.0295]]], depth: 0.0003, material: ink },
          { outline: [[-0.069, -0.0262], [-0.017, -0.0262], [-0.017, 0.0262], [-0.069, 0.0262]], holes: [[[-0.0682, -0.0254], [-0.0178, -0.0254], [-0.0178, 0.0254], [-0.0682, 0.0254]]], depth: 0.0003, material: ink },
          { outline: [[0.017, -0.0262], [0.069, -0.0262], [0.069, 0.0262], [0.017, 0.0262]], holes: [[[0.0178, -0.0254], [0.0682, -0.0254], [0.0682, 0.0254], [0.0178, 0.0254]]], depth: 0.0003, material: ink },
          each([-1, 1], s => ({ text: "100", height: 0.0145, at: [s * 0.043, -0.0072, 0], material: ink })),
          each([-1, 1], s => each([0.0125, -0.0185], z => ({ box: [0.036, 0.0024, 0.0003], at: [s * 0.043, z, 0], material: ink }))),
          { text: "10 000", height: 0.0052, at: [0, -0.0026, -0.0006], material: { color: "#8a2a20", rough: 0.8 } },
        ], at: [0, 0.0121, 0], turn: [0, 90, 0] },
      ],
      at: [x, y, 0], turn: [a, 0, 0],
    })),
  ],
})
