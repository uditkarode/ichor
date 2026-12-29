import { each, model } from "ichor"

const paint = { of: "plastic", color: "#2c4f79", rough: 0.42 } as const
const r = 0.286

export default model({
  size: [0.59, 0.88, 0.59],
  weight: 20,
  made_of: "metal",
  stands: "floor",
  words: "drum, metal barrel, steel drum, fuel barrel, oil barrel, toxic waste barrel",
  parts: [
    // Two rings stick out of the wall, and the rims at both ends go beyond the lids.
    {
      lathe: [
        [0.27, 0.015], [0.283, 0.012], [0.283, 0], [0.2925, 0], [0.2925, 0.016], [r, 0.024], [r, 0.27], [r + 0.0085, 0.285], [r + 0.0085, 0.297], [r, 0.312], [r, 0.568],
        [r + 0.0085, 0.583], [r + 0.0085, 0.595], [r, 0.61], [r, 0.856], [0.2925, 0.864], [0.2925, 0.88], [0.283, 0.88], [0.283, 0.866], [0.27, 0.862], [0, 0.864],
      ],
      round: 0.002, material: paint,
    },
    each([[0.19, 0.036], [-0.2, 0.022]], ([x, a]) => [
      { lathe: [[a + 0.012, 0], [a + 0.012, 0.003], [a, 0.006], [a, 0.013], [a - 0.004, 0.015], [a - 0.004, 0.009], [0, 0.009]], round: 0.001, at: [x, 0.863, 0.05], material: "steel" },
      { box: [a * 1.3, 0.004, 0.006], round: 0.0015, at: [x, 0.872, 0.05], turn: [30, 0, 0], grain: "x", material: "steel" },
    ]),
    // A sign for what burns easily.
    {
      at: [0, 0.44, 0], parts: [
        { tube: Array.from({ length: 9 }, (_, i) => { const a = (i - 4) * 0.083; return [Math.sin(a) * (r + 0.0005), 0, -Math.cos(a) * (r + 0.0005)] as const }), radius: 0.095, flat: 0.008, material: { color: "#d9a514", rough: 0.5 } },
        { outline: [[0, 0.055], [0.022, 0.02], [0.034, -0.012], [0.026, -0.042], [0, -0.055], [-0.026, -0.042], [-0.034, -0.012], [-0.02, 0.008], [-0.014, 0.028]], holes: [[[0, -0.008], [0.013, -0.026], [0.008, -0.043], [-0.008, -0.043], [-0.013, -0.026]]], depth: 0.006, round: 0.0004, at: [0, 0, -r - 0.0012], material: { color: "#15120a", rough: 0.6 } },
      ],
    },
  ],
})
