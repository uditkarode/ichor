import { each, model } from "ichor"

const [w, h, d] = [1.8, 2.3, 0.16]
const cloth = { of: "cloth", color: "#5b1d22" } as const
const rod = h - 0.05
/** The folds of one half, as an outline from above: they get wider and narrower a little. */
const folds = (thick: number) => Array.from({ length: 57 }, (_, i) => {
  const t = i / 56
  const x = 0.03 + t * 0.66 + Math.sin(t * 9) * 0.006
  return [x, Math.cos(t * Math.PI * 14) * (0.034 + 0.01 * Math.sin(t * 23)) + thick] as const
})
const half = [...folds(-0.0022), ...folds(0.0022).reverse()]

export default model({
  size: [w, h, d],
  weight: 2.5,
  made_of: "fabric",
  stands: "wall",
  words: "red curtain, drapes, window curtain, stage curtain, curtains",
  parts: [
    // Two halves that are open in the middle, on rings on a rod.
    each([-1, 1], x => [
      { outline: half.map(([a, z]) => [x * (0.865 - a), z] as const), depth: rod - 0.045, round: 0.0008, at: [0, (rod - 0.045) / 2 + 0.012, -0.02], turn: [0, 90, 0], material: cloth },
      each(8, i => ({ ring: [0.02, 0.0025], at: [x * (0.835 - i * 0.0943), rod - 0.0125, -0.02], turn: [0, 0, 90], material: "brass" })),
      { lathe: [[0.0125, 0], [0.017, 0.004], [0.012, 0.012], [0.024, 0.032], [0.019, 0.05], [0, 0.058]], at: [x * (w / 2 - 0.058), rod, -0.02], turn: [0, 0, x * -90], material: "brass" },
      { box: [0.024, 0.07, 0.006], round: 0.002, at: [x * 0.8, rod - 0.035, d / 2 - 0.003], material: "brass" },
      { cylinder: [0.006, 0.095], at: [x * 0.8, rod, d / 2 - 0.002], turn: [0, -90, 0], material: "brass" },
      { box: [0.68, 0.02, 0.006], round: 0.002, at: [x * 0.505, rod - 0.055, 0.016], material: cloth },
    ]),
    { cylinder: [0.0125, w - 0.11], at: [(w - 0.11) / 2, rod, -0.02], turn: [0, 0, 90], material: "brass" },
  ],
})
