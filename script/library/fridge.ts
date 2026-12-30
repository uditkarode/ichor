import { each, model } from "ichor"

const [w, h, d] = [0.6, 1.72, 0.7]
const enamel = { color: "#cfd4cf", rough: 0.2 } as const
const chrome = { color: "#b7babc", rough: 0.12, metal: true } as const
const front = -d / 2 + 0.085

export default model({
  size: [w, h, d],
  weight: 65,
  made_of: "metal",
  stands: "floor",
  handle: [-0.25, 1, -0.34],
  words: "refrigerator, freezer, icebox, white fridge",
  parts: [
    // The body, a small door above a large one, and dark rubber between them.
    { box: [w, h - 0.055, 0.54], round: 0.03, at: [0, 0.05, d / 2 - 0.272], material: enamel },
    { box: [w - 0.02, 0.05, 0.5], round: 0.004, at: [0, 0.012, d / 2 - 0.27], material: { color: "#1c1d1e", rough: 0.6 } },
    each([[0.075, 1.14], [1.235, 0.475]] as const, ([y, high]) => [
      { box: [w - 0.03, high - 0.02, 0.02], round: 0.004, at: [0, y + 0.01, front + 0.018], material: { of: "rubber", color: "#2a2b2c" } },
      { box: [w, high, 0.055], round: 0.024, swell: 0.006, at: [0, y, front - 0.012], material: enamel },
    ]),
    // Long handles on the right, a badge, and the rail at the foot.
    each([[0.86, 0.3], [1.29, 0.24]] as const, ([y, long]) => ({ parts: [
      { tube: [[0, 0, 0.008], [0, 0.006, -0.026], [0, 0.03, -0.034], [0, long - 0.03, -0.034], [0, long - 0.006, -0.026], [0, long, 0.008]], radius: [0.013, 0.011, 0.0095, 0.0095, 0.011, 0.013], material: chrome },
      each([0, long], b => ({ lathe: [[0.02, 0], [0.019, 0.004], [0.012, 0.007]], at: [0, b, 0.002], turn: [0, -90, 0], material: chrome })),
    ], at: [-w / 2 + 0.05, y, front - 0.0435] })),
    { parts: [
      { outline: [[-0.055, -0.013], [0.055, -0.013], [0.06, 0], [0.055, 0.013], [-0.055, 0.013], [-0.06, 0]], depth: 0.005, corners: 0.005, round: 0.0015, material: chrome },
      { text: "NORDIC", height: 0.0125, at: [0, -0.0063, -0.0024], material: { color: "#7a1c18", rough: 0.4 } },
    ], at: [0.17, 1.575, front - 0.0455] },
    each(9, i => ({ box: [0.044, 0.01, 0.004], round: 0.0015, at: [(i - 4) * 0.058, 0.03, d / 2 - 0.522], material: { color: "#3a3c3d", rough: 0.5 } })),
    each([-1, 1], x => each([-0.2, 0.26], z => ({ cylinder: [0.018, 0.014], at: [x * 0.24, 0, z], material: "rubber" }))),
  ],
})
