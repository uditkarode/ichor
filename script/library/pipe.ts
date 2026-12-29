import { each, model } from "ichor"

const [w, h, d] = [0.2, 2.4, 0.275]
const paint = { of: "iron", color: "#5a6a63", rough: 0.5 } as const
const z = 0.03
/** Two flat rings with bolts through them. */
const flange = (y: number) => ({ parts: [
  { lathe: [[0.045, -0.018], [0.088, -0.017], [0.09, -0.015], [0.09, -0.003], [0.088, -0.0015], [0.086, 0], [0.088, 0.0015], [0.09, 0.003], [0.09, 0.015], [0.088, 0.017], [0.045, 0.018]], round: 0.001, material: paint },
  each(8, i => ({ parts: [
    { lathe: [[0, -0.031], [0.006, -0.03], [0.006, -0.026], [0.0105, -0.026], [0.0105, -0.0185]], round: 0.0008, at: [0, 0, -0.071], material: "steel" },
    { lathe: [[0.0105, 0.0185], [0.0105, 0.026], [0.006, 0.026], [0.006, 0.03], [0, 0.031]], round: 0.0008, at: [0, 0, -0.071], material: "steel" },
  ], turn: [i * 45, 0, 0] })),
], at: [0, y, z] }) as const

export default model({
  size: [w, h, d],
  weight: 40,
  made_of: "metal",
  stands: "floor",
  handle: [0, 1.15, -0.12],
  words: "water pipe, steam pipe, pipe with a valve, valve, metal pipe, industrial pipe",
  parts: [
    { cylinder: [0.055, h], round: 0.002, at: [0, 0, z], material: paint },
    flange(0.42),
    flange(1.98),
    // A valve in the middle, with a wheel that looks to the front.
    { lathe: [[0.055, 1.02], [0.066, 1.03], [0.072, 1.06], [0.083, 1.1], [0.086, 1.15], [0.083, 1.2], [0.072, 1.24], [0.066, 1.27], [0.055, 1.28]], at: [0, 0, z], material: paint },
    { parts: [
      { lathe: [[0.055, 0.06], [0.058, 0.09], [0.064, 0.094], [0.064, 0.104], [0.036, 0.108], [0.028, 0.125], [0.022, 0.13], [0.0095, 0.132], [0.0095, 0.168], [0, 0.169]], round: 0.0012, material: paint },
      each(6, i => ({ parts: [{ cylinder: [0.0065, 0.007], round: 0.001, at: [0, 0.103, -0.052], material: "steel" }], turn: [i * 60, 0, 0] })),
      { lathe: [[0.018, 0.146], [0.019, 0.15], [0.019, 0.162], [0.0095, 0.166], [0.0095, 0.1745], [0, 0.175]], round: 0.001, material: { of: "iron", color: "#8c2018", rough: 0.42 } },
      { ring: [0.082, 0.0085], at: [0, 0.1455, 0], material: { of: "iron", color: "#8c2018", rough: 0.42 } },
      each(5, i => ({ parts: [{ tube: [[0, 0.156, -0.014], [0, 0.1505, -0.045], [0, 0.154, -0.08]], radius: 0.0062, flat: 0.7, material: { of: "iron", color: "#8c2018", rough: 0.42 } }], turn: [i * 72, 0, 0] })),
    ], at: [0, 1.15, z], turn: [0, -90, 0] },
    // Clamps hold it to the wall.
    each([0.8, 1.6], y => [
      { lathe: [[0.0555, -0.02], [0.0595, -0.0195], [0.0595, 0.0195], [0.0555, 0.02]], round: 0.0008, at: [0, y, z], material: "steel" },
      { box: [0.17, 0.04, 0.005], round: 0.001, at: [0, y - 0.02, z + 0.002], grain: "x", material: "steel" },
      each([-1, 1], x => [
        { cylinder: [0.006, d / 2 - z], at: [x * 0.074, y, z - 0.002], turn: [0, 90, 0], material: "steel" },
        { lathe: [[0.0105, 0], [0.0105, 0.007], [0.006, 0.008], [0.006, 0.013], [0, 0.0135]], round: 0.0008, at: [x * 0.074, y, z - 0.001], turn: [0, -90, 0], material: "steel" },
      ]),
      { box: [0.2, 0.06, 0.006], round: 0.001, at: [0, y - 0.03, d / 2 - 0.003], grain: "x", material: "steel" },
    ]),
  ],
})
