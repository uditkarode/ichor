import { each, model } from "ichor"

const [w, h, d] = [0.44, 0.034, 0.135]
const u = 0.0191
const shell = { of: "plastic", color: "#232527", rough: 0.5 } as const
/** The widths of the keys in each row, from the back to the front. Gaps are negative. */
const rows = [
  [1, -1, 1, 1, 1, 1, -0.5, 1, 1, 1, 1, -0.5, 1, 1, 1, 1, -0.25, 1, 1, 1],
  [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, -0.25, 1, 1, 1, -0.25, 1, 1, 1, 1],
  [1.5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1.5, -0.25, 1, 1, 1, -0.25, 1, 1, 1, 1],
  [1.75, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2.25, -3.5, 1, 1, 1, 1],
  [2.25, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2.75, -1.25, 1, -1.25, 1, 1, 1, 1],
  [1.25, 1.25, 1.25, 6.25, 1.25, 1.25, 1.25, 1.25, -0.25, 1, 1, 1, -0.25, 2, 1, 1],
] as const
const keys = rows.flatMap((row, r) => {
  let x = 0
  return row.flatMap(wide => {
    x += Math.abs(wide)
    return wide < 0 ? [] : [{ x: x - wide / 2, wide, r }]
  })
})

export default model({
  size: [w, h, d],
  hold: { grip: "two_hands", at: [0, 0.017, 0] },
  weight: 0.8,
  made_of: "plastic",
  stands: "floor",
  body: "thin",
  words: "computer keyboard, pc keyboard",
  parts: [
    // It leans to the front on two feet.
    { parts: [
      { box: [w, 0.016, d], round: 0.005, at: [0, 0, 0], material: shell },
      { box: [22.6 * u, 0.002, 6.3 * u], at: [0, 0.0148, 0.002], material: { color: "#0b0c0d", rough: 0.8 } },
      each(keys, ({ x, wide, r }) => ({
        parts: [
          { box: [wide * u - 0.0016, 0.004, u - 0.0016], round: 0.0012, at: [0, 0, 0], material: { of: "plastic", color: wide > 1 || r === 0 ? "#3a3d40" : "#55585b", rough: 0.55 } },
          { box: [wide * u - 0.0056, 0.006, u - 0.0056], round: 0.0014, at: [0, 0.0012, 0.0006], material: { of: "plastic", color: wide > 1 || r === 0 ? "#3a3d40" : "#55585b", rough: 0.55 } },
          wide === 1 ? { box: [0.0024, 0.0003, 0.0036], at: [0.0032, 0.0071, 0.0035], material: { color: "#d8dad8", rough: 0.6 } } : { box: [0.0052, 0.0003, 0.0018], at: [0, 0.0071, 0.002], material: { color: "#d8dad8", rough: 0.6 } },
        ],
        at: [11.22 * u - x * u, 0.0158, (2.55 - r) * u + 0.001],
      })),
      each([0, 1, 2], i => ({ box: [0.006, 0.0008, 0.0022], round: 0.0003, at: [-0.165 - i * 0.017, 0.0158, 0.0535], material: { color: "#6dff9a", glow: i === 0 ? 1500 : 5 } })),
    ], at: [0, 0.0052, 0], turn: [0, -4.4, 0] },
    each([-1, 1], x => ({ box: [0.03, 0.012, 0.006], round: 0.002, at: [x * 0.17, 0, 0.05], material: shell })),
    { box: [w - 0.05, 0.003, 0.008], round: 0.001, at: [0, 0, -0.054], material: "rubber" },
  ],
})
