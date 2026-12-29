import { each, model } from "ichor"

const [w, h, d] = [1, 2, 0.32]
const boards = [0.09, 0.47, 0.83, 1.19, 1.55]
const cloths = ["#5a1f1c", "#1f3350", "#2f4630", "#6b4a22", "#2a2320", "#7a6a4a", "#40283e", "#8a3a22", "#23484a", "#b3a684"] as const
/** A number from 0 to 1 that is another one for each `n`, and the same each time. */
const dice = (n: number): number => { const x = Math.sin(n * 127.1 + 11.7) * 43758.5453; return x - Math.floor(x) }

/** The books of one board: where each begins, how thick, high and deep it is, and how far it leans. */
const row = (board: number): { x: number; thick: number; high: number; deep: number; lean: number; n: number }[] => {
  const out = []
  let x = -w / 2 + 0.035
  for (let i = 0; x < w / 2 - 0.09; i++) {
    const n = board * 50 + i
    const thick = 0.018 + dice(n) * 0.034
    // Here and there some are missing, and the next one leans.
    const gap = dice(n + 0.4) > 0.93
    const high = 0.2 + dice(n * 3.3) * 0.085
    out.push({ x: x + (gap ? 0.045 : 0), thick, high, deep: 0.15 + dice(n * 1.7) * 0.06, lean: gap ? 11 : 0, n })
    x += thick + 0.0012 + (gap ? 0.05 : 0)
  }
  return out
}

export default model({
  size: [w, h, d],
  weight: 90,
  made_of: "wood",
  stands: "floor",
  words: "bookshelf, shelf with books, books, shelf of books, library shelf",
  parts: [
    each([-1, 1], x => ({ box: [0.026, h - 0.05, d - 0.02], round: 0.002, at: [x * (w / 2 - 0.02), 0, 0.01], material: "walnut" })),
    // A moulding on top, and a plinth.
    { box: [w, 0.022, d], round: 0.005, at: [0, h - 0.022, 0], grain: "x", material: "walnut" },
    { box: [w - 0.02, 0.03, d - 0.015], round: 0.009, at: [0, h - 0.05, 0.006], grain: "x", material: "walnut" },
    { box: [w - 0.01, 0.085, d - 0.01], round: 0.005, at: [0, 0, 0.004], grain: "x", material: "walnut" },
    each(boards, y => ({ box: [w - 0.06, 0.024, d - 0.03], round: 0.003, at: [0, y - 0.004, 0.012], grain: "x", material: "walnut" })),
    { box: [w - 0.05, h - 0.12, 0.008], at: [0, 0.08, d / 2 - 0.009], material: "walnut" },
    each(boards, (y, board) => each(row(board), b => ({
      at: [-(b.x + b.thick / 2), y + 0.02, -d / 2 + 0.045 + b.deep / 2], turn: [0, 0, b.lean],
      parts: [
        // The cover with a round back, the pages, and lines on the back.
        { outline: [[-b.thick / 2, b.deep / 2], [-b.thick / 2, -b.deep / 2 + 0.004], [0, -b.deep / 2 - 0.002], [b.thick / 2, -b.deep / 2 + 0.004], [b.thick / 2, b.deep / 2], [b.thick / 2 - 0.003, b.deep / 2], [b.thick / 2 - 0.003, -b.deep / 2 + 0.007], [-b.thick / 2 + 0.003, -b.deep / 2 + 0.007], [-b.thick / 2 + 0.003, b.deep / 2]], depth: b.high, round: 0.0008, at: [0, b.high / 2, 0], turn: [0, 90, 0], material: { of: b.n % 3 ? "cloth" : "leather", color: cloths[Math.floor(dice(b.n * 2.1) * cloths.length)]!, rough: 0.62 } },
        { box: [b.thick - 0.006, b.high - 0.008, b.deep - 0.012], round: 0.0004, at: [0, 0.004, 0.002], material: "paper" },
        ...(b.n % 4 === 1 ? [] : [each([0.14, 0.2, 0.78], y => ({ box: [b.thick * 0.86, 0.0022, 0.002], round: 0.0004, at: [0, b.high * y, -b.deep / 2 - 0.0006], material: { of: "brass", color: "#c79a3c" } }))]),
      ],
    }))),
  ],
})
