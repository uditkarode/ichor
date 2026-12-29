import { each, model } from "ichor"

const orange = { of: "rubber", color: "#c74a12", rough: 0.5 } as const
/** The radius of the cone at a height. */
const r = (y: number) => 0.142 - (y - 0.03) * 0.174

export default model({
  size: [0.38, 0.75, 0.38],
  hold: { grip: "around", at: [0, 0.68, 0], thumb: "top", thick: 0.058 },
  weight: 3,
  made_of: "rubber",
  stands: "floor",
  words: "cone, road cone, pylon",
  parts: [
    { outline: [[-0.19, -0.13], [-0.13, -0.19], [0.13, -0.19], [0.19, -0.13], [0.19, 0.13], [0.13, 0.19], [-0.13, 0.19], [-0.19, 0.13]], depth: 0.024, corners: 0.008, round: 0.005, at: [0, 0.017, 0], turn: [0, 90, 0], material: { of: "rubber", color: "#1b1c1d" } },
    each(4, i => ({ parts: [{ box: [0.09, 0.008, 0.04], round: 0.003, at: [0, 0, -0.155], material: { of: "rubber", color: "#1b1c1d" } }], turn: [i * 90, 0, 0] })),
    { lathe: [[0.158, 0.026], [0.157, 0.034], [0.146, 0.04], [r(0.06), 0.06], [r(0.74), 0.74], [r(0.74) - 0.003, 0.748], [r(0.74) - 0.007, 0.748], [r(0.7) - 0.007, 0.7], [0, 0.7]], round: 0.002, material: orange },
    // Bands that throw light back, with a fine pattern.
    each([[0.3, 0.43], [0.52, 0.6]] as const, ([from, to]) => ({ lathe: [[r(from), from], [r(from) + 0.0012, from + 0.0008], [r(to) + 0.0012, to - 0.0008], [r(to), to]], round: 0.0003, material: { color: "#d5d8d8", rough: 0.28 } })),
    each([[0.3, 0.43], [0.52, 0.6]] as const, ([from, to]) => each(Math.round((to - from) / 0.0185), i => { const y = from + 0.0085 + i * 0.0185; return { ring: [r(y) + 0.0007, 0.0008], at: [0, y, 0], material: { color: "#b9bdbd", rough: 0.2 } } })),
  ],
})
