import { each, model } from "ichor"

const paint = { of: "plastic", color: "#1f4a3d", rough: 0.28 } as const

export default model({
  size: [0.18, 0.47, 0.3],
  hold: { grip: "around", at: [0, 0.06, 0.04], thumb: "top", thick: 0.034 },
  weight: 1.8,
  made_of: "metal",
  stands: "floor",
  words: "table lamp, reading lamp, office lamp, desk light, work lamp",
  parts: [{ parts: [
    { lathe: [[0.088, 0], [0.09, 0.01], [0.084, 0.02], [0.03, 0.027], [0.018, 0.034]], round: 0.003, at: [0, 0, 0.09], material: paint },
    { cylinder: [0.0105, 0.035], at: [0, 0.02, 0.09], material: "steel" },
    // Two pairs of arms with joints and springs.
    each([-1, 1], x => [
      { tube: [[x * 0.012, 0.05, 0.09], [x * 0.012, 0.27, 0.185]], radius: 0.0032, material: "steel" },
      { tube: [[x * 0.012, 0.27, 0.185], [x * 0.012, 0.43, -0.03]], radius: 0.0032, material: "steel" },
      {
        tube: Array.from({ length: 73 }, (_, i) => {
          const a = (i * Math.PI) / 3, t = i / 72
          return [x * 0.012 + Math.cos(a) * 0.0055, 0.075 + t * 0.075 + Math.sin(a) * 0.0024, 0.0945 + t * 0.0325 - Math.sin(a) * 0.005] as const
        }),
        radius: 0.0009, material: "steel",
      },
    ]),
    each([[0.05, 0.09], [0.27, 0.185], [0.43, -0.03]], ([y, z]) => [
      { cylinder: [0.011, 0.034], round: 0.002, at: [0.017, y, z], turn: [0, 0, 90], material: paint },
      { lathe: [[0.0065, 0], [0.0065, 0.004], [0, 0.0045]], at: [0.017, y, z], turn: [0, 0, -90], material: "steel" },
    ]),
    // The shade, open to the bottom, and the bulb in it.
    {
      at: [0, 0.425, -0.06], turn: [0, -28, 0],
      parts: [
        { lathe: [[0.078, -0.105], [0.066, -0.06], [0.034, -0.02], [0.022, 0], [0.021, 0.035], [0.015, 0.042], [0, 0.042], [0, 0.036], [0.0195, 0.033], [0.0205, 0], [0.032, -0.021], [0.0645, -0.061], [0.0765, -0.105], [0.078, -0.105]], round: 0.0006, material: paint },
        { lathe: [[0, -0.092], [0.02, -0.086], [0.0275, -0.066], [0.022, -0.045], [0.0125, -0.028], [0.0125, -0.005]], material: { color: "#fff0d8", glow: 60000 } },
        { ring: [0.0775, 0.0014], at: [0, -0.1064, 0], material: "steel" },
      ],
    },
    { tube: [[0, 0.012, 0.17], [0.01, 0.004, 0.19], [0.03, 0.0035, 0.2]], radius: 0.003, material: "rubber" },
  ], at: [0, 0, -0.054] }],
})
