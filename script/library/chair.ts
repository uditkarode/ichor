import { each, model } from "ichor"

export default model({
  size: [0.44, 0.88, 0.5],
  top: 0.455,
  hold: { grip: "two_hands", at: [0, 0.44, 0] },
  weight: 5,
  made_of: "wood",
  stands: "floor",
  seat: [0, 0.455, 0],
  words: "wooden chair, kitchen chair, dining chair, seat",
  parts: [
    { box: [0.43, 0.026, 0.41], round: 0.011, at: [0, 0.43, -0.03], grain: "x", material: "oak" },
    // Legs that spread, with rungs between them.
    each([-1, 1], x => ({ tube: [[x * 0.195, 0, -0.215], [x * 0.165, 0.435, -0.185]], radius: [0.013, 0.0185], material: "oak" })),
    each([-1, 1], x => ({ tube: [[x * 0.195, 0, 0.235], [x * 0.17, 0.44, 0.145], [x * 0.175, 0.62, 0.155], [x * 0.185, 0.84, 0.215]], radius: [0.014, 0.0185, 0.017, 0.0135], material: "oak" })),
    each([-1, 1], x => ({ tube: [[x * 0.183, 0.18, -0.2], [x * 0.183, 0.18, 0.195]], radius: [0.009, 0.009], material: "oak" })),
    { tube: [[-0.18, 0.25, -0.198], [0.18, 0.25, -0.198]], radius: 0.0095, material: "oak" },
    { tube: [[-0.178, 0.25, 0.185], [0.178, 0.25, 0.185]], radius: 0.0095, material: "oak" },
    each([[0, 0.39, -0.185, 0], [0, 0.39, 0.142, 0], [-0.168, 0.39, -0.02, 90], [0.168, 0.39, -0.02, 90]], ([x, y, z, a]) => ({ box: [0.32, 0.044, 0.018], round: 0.003, at: [x, y, z], turn: [a, 0, 0], grain: "x", material: "oak" })),
    // A curved board at the top, one in the middle, and three staves.
    { tube: [[-0.2, 0.825, 0.207], [-0.1, 0.832, 0.228], [0.1, 0.832, 0.228], [0.2, 0.825, 0.207]], radius: [0.034, 0.044, 0.044, 0.034], flat: 0.2, material: "oak" },
    { tube: [[-0.172, 0.55, 0.148], [-0.08, 0.55, 0.162], [0.08, 0.55, 0.162], [0.172, 0.55, 0.148]], radius: 0.021, flat: 0.32, material: "oak" },
    each([-0.09, 0, 0.09], x => ({ tube: [[x, 0.56, 0.163], [x, 0.68, 0.178], [x, 0.8, 0.222]], radius: 0.011, flat: 0.55, material: "oak" })),
  ],
})
