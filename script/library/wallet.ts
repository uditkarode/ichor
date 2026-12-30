import { each, model } from "ichor"

const [w, h, d] = [0.115, 0.024, 0.095]
const hide = { of: "leather", color: "#4a2a18" } as const
const thread = { color: "#8c6338", rough: 0.8 } as const
const note = { of: "paper", color: "#9fb08c" } as const

export default model({
  size: [w, h, d],
  hold: { grip: "flat", thumb: "back", palm: "bottom" },
  weight: 0.12,
  made_of: "fabric",
  stands: "floor",
  body: "thin",
  words: "purse, billfold, leather wallet",
  parts: [
    // Folded once, with the fold on the left, and notes that stick out.
    { box: [w - 0.003, 0.0075, d], round: 0.0032, swell: 0.001, at: [-0.0015, 0.0003, 0], material: hide },
    { box: [w - 0.003, 0.0075, d], round: 0.0032, swell: 0.0018, at: [-0.0015, 0.0142, 0], turn: [0, 0, -1.2], material: hide },
    { tube: [[0.049, 0.0038, -0.0465], [0.049, 0.0038, 0.0465]], radius: 0.0036, material: hide },
    { outline: [[0, 0.0005], [0.0052, 0.0014], [0.0078, 0.007], [0.0078, 0.0158], [0.0052, 0.021], [0, 0.0218], [0, 0.0145], [0.002, 0.0135], [0.002, 0.0085], [0, 0.0075]], depth: d - 0.001, round: 0.002, at: [0.0492, 0, 0], material: hide },
    each([[0.098, 0.0085, 0.006], [0.094, 0.0102, 0.0035], [0.1, 0.0118, 0.0075]] as const, ([long, y, out], i) => ({ box: [long, 0.0008, d - 0.01], round: 0.0002, at: [-out, y, -0.001], turn: [i - 1, 0, 0], material: note })),
    { box: [0.086, 0.001, 0.05], round: 0.0003, at: [-0.0185, 0.0132, 0.006], turn: [1, 0, 0], material: { of: "plastic", color: "#2c5f93", rough: 0.3 } },
    // Seams along the edges, a stamp and a clasp.
    each([-1, 1], z => each(24, i => ({ box: [0.0026, 0.0006, 0.0007], round: 0.0003, at: [0.046 - i * 0.0042, 0.0219 - i * 0.00004, z * (d / 2 - 0.0042)], turn: [0, 0, -1.2], material: thread }))),
    each(20, i => ({ box: [0.0007, 0.0006, 0.0026], round: 0.0003, at: [-0.0515, 0.0204, 0.0405 - i * 0.00426], material: thread })),
    { lathe: [[0.0062, 0], [0.0062, 0.0012], [0.0045, 0.0022], [0, 0.0024]], at: [-0.043, 0.0208, 0], material: "brass" },
  ],
})
