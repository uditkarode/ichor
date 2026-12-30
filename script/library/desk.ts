import { each, model } from "ichor"

const [w, h, d] = [1.4, 0.75, 0.7]
const wood = "walnut"
const front = -d / 2

export default model({
  size: [w, h, d],
  weight: 55,
  made_of: "wood",
  stands: "floor",
  words: "writing desk, office desk, wooden desk, work table, bureau",
  parts: [
    // A top of leather in a wooden rim.
    { box: [w, 0.032, d], round: 0.006, at: [0, h - 0.032, 0], grain: "x", material: wood },
    { box: [w - 0.26, 0.002, d - 0.2], round: 0.0008, at: [0, h - 0.0012, 0], material: { of: "leather", color: "#1f3a2c", rough: 0.5 } },
    { outline: [[-w / 2 + 0.122, -d / 2 + 0.092], [w / 2 - 0.122, -d / 2 + 0.092], [w / 2 - 0.122, d / 2 - 0.092], [-w / 2 + 0.122, d / 2 - 0.092]], holes: [[[-w / 2 + 0.128, -d / 2 + 0.098], [w / 2 - 0.128, -d / 2 + 0.098], [w / 2 - 0.128, d / 2 - 0.098], [-w / 2 + 0.128, d / 2 - 0.098]]], depth: 0.002, round: 0.0004, at: [0, h, 0], turn: [0, 90, 0], material: "brass" },
    // Two chests of drawers on low plinths, and a panel between them at the back.
    each([-1, 1], s => ({
      at: [s * (w / 2 - 0.235), 0, 0.01],
      parts: [
        { box: [0.4, 0.05, d - 0.12], at: [0, 0, 0.01], grain: "z", material: wood },
        { box: [0.42, h - 0.08, d - 0.08], round: 0.003, at: [0, 0.048, 0], material: wood },
        each([[0.066, 0.29], [0.37, 0.16], [0.545, 0.15]], ([y, high]) => [
          { box: [0.386, high, 0.016], round: 0.004, at: [0, y, front + 0.035], grain: "x", material: wood },
          each([-0.055, 0.055], x => ({ lathe: [[0.012, 0], [0.012, 0.002], [0.005, 0.005], [0.005, 0.016]], at: [x, y + high * 0.55, front + 0.028], turn: [0, -90, 0], material: "brass" })),
          { tube: [[-0.055, y + high * 0.55, front + 0.013], [-0.05, y + high * 0.55 - 0.028, front + 0.009], [0.05, y + high * 0.55 - 0.028, front + 0.009], [0.055, y + high * 0.55, front + 0.013]], radius: [0.0035, 0.004, 0.004, 0.0035], bend: 0.02, material: "brass" },
          { outline: [[-0.009, -0.012], [0.009, -0.012], [0.011, 0.004], [0, 0.014], [-0.011, 0.004]], holes: [[[-0.0015, -0.006], [0.0015, -0.006], [0.0015, 0.003], [-0.0015, 0.003]]], depth: 0.002, round: 0.0006, at: [0, y + high * 0.55 + 0.03, front + 0.0265], material: "brass" },
        ]),
      ],
    })),
    { box: [w - 0.86, 0.42, 0.018], at: [0, h - 0.45, d / 2 - 0.07], grain: "x", material: wood },
    // The drawer in the middle.
    { box: [w - 0.9, 0.085, d - 0.12], at: [0, h - 0.12, 0.02], grain: "z", material: wood },
    { box: [w - 0.91, 0.074, 0.016], round: 0.004, at: [0, h - 0.113, front + 0.075], grain: "x", material: wood },
    each([-1, 1], x => ({ lathe: [[0.008, 0], [0.006, 0.006], [0.006, 0.012], [0.012, 0.018], [0.0125, 0.024], [0, 0.029]], at: [x * 0.12, h - 0.076, front + 0.067], turn: [0, -90, 0], material: "brass" })),
  ],
})
