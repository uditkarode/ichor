import { each, model } from "ichor"

const high = 0.9
/** The radius at a height, which is largest in the middle. */
const wide = (y: number): number => 0.255 + 0.058 * (1 - ((y - high / 2) / (high / 2)) ** 2)
const staves = 20
/** One of six boards of a lid, with round ends where it meets the wall. */
const board = (i: number): (readonly [number, number])[] => {
  const r = wide(high) - 0.012, step = r / 3, low = i * step - r
  const end = (k: number): number => Math.sqrt(Math.max(r * r - (low + (k / 6) * step) ** 2, 0.0001))
  return [...Array.from({ length: 7 }, (_, k) => [end(k), low + 0.0006 + (k / 6) * (step - 0.0012)] as const), ...Array.from({ length: 7 }, (_, k) => [-end(6 - k), low + 0.0006 + ((6 - k) / 6) * (step - 0.0012)] as const)]
}

export default model({
  size: [0.63, high, 0.63],
  weight: 45,
  made_of: "wood",
  stands: "floor",
  words: "wine barrel, wooden barrel, cask, keg",
  parts: [
    { lathe: [[wide(0) - 0.03, 0.035], [wide(0.45) - 0.02, 0.45], [wide(high) - 0.03, high - 0.035]], material: { color: "#1a1109", rough: 0.9 } },
    // Each stave is bent, and there is a line between two of them.
    each(staves, i => ({
      turn: [i * (360 / staves), 0, 0],
      parts: [{ tube: [0, 0.1, 0.25, 0.45, 0.65, 0.8, 0.9].map(y => [0, y, -wide(y) + 0.008] as const), radius: [0, 0.1, 0.25, 0.45, 0.65, 0.8, 0.9].map(y => (wide(y) * Math.PI) / staves - 0.0004), flat: 0.24, material: { of: "oak", color: i % 3 ? "#8a6238" : "#7c5630", rough: 0.6 } }],
    })),
    // Hoops of iron with a rivet, and lids that lie a little deeper.
    each([0.02, 0.15, 0.3, 0.56, 0.71, 0.84], (y, i) => [
      { lathe: [[wide(y) + 0.001, y], [wide(y + 0.04) + 0.001, y + 0.04], [wide(y + 0.04) + 0.0045, y + 0.04], [wide(y) + 0.0045, y], [wide(y) + 0.001, y]], round: 0.0008, material: "iron" },
      each([-1, 1], k => ({ parts: [{ ball: [0.011, 0.011, 0.007], at: [0, y + 0.0145, -wide(y + 0.02) - 0.005], material: "iron" }], turn: [i * 50 + k * 3, 0, 0] })),
    ]),
    each([0.028, high - 0.045], y => each(6, i => ({ outline: board(i), depth: 0.018, round: 0.0015, at: [0, y + 0.009, 0], turn: [0, 90, 0], grain: "x", material: { of: "oak", color: "#8a6238", rough: 0.6 } }))),
    { cylinder: [0.022, 0.012], at: [0, 0.45, -wide(0.45) + 0.002], turn: [0, -90, 0], material: "pine" },
  ],
})
