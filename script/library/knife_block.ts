import { each, model } from "ichor"

const [w, h, d] = [0.11, 0.295, 0.21]
const handle = { of: "plastic", color: "#17181a", rough: 0.4 } as const
const lean = 28

export default model({
  size: [w, h, d],
  hold: { grip: "two_hands", at: [0, 0.08, 0] },
  weight: 2.5,
  made_of: "wood",
  stands: "floor",
  words: "knives, kitchen knives, knife holder",
  parts: [
    // The block leans back, with a foot below it.
    { outline: [[-0.095, 0], [0.045, 0], [0.045, 0.012], [0.094, 0.144], [-0.005, 0.2], [-0.095, 0.03]], depth: w - 0.006, round: 0.003, corners: 0.004, at: [0, 0, 0], turn: [90, 0, 0], material: { of: "oak", color: "#b98a55" } },
    // The handles of knives in two rows, and of scissors.
    { parts: [
      each([[0.034, 0.026, 0.02, 0.118], [0.0, 0.026, 0.02, 0.122], [-0.034, 0.026, 0.018, 0.112], [0.036, -0.018, 0.016, 0.098], [0.013, -0.018, 0.016, 0.1]] as const, ([x, z, wide, long]) => ({ parts: [
        { box: [0.0135, 0.008, wide + 0.004], round: 0.002, at: [0, -0.002, 0], grain: "z", material: "steel" },
        { outline: [[-wide / 2, 0.004], [wide / 2, 0.004], [wide * 0.46, long * 0.5], [wide * 0.62, long * 0.9], [wide * 0.4, long], [-wide * 0.42, long], [-wide * 0.5, long * 0.5]], depth: 0.0155, round: 0.005, corners: 0.004, turn: [90, 0, 0], material: handle },
        each([0.25, 0.55, 0.82], y => ({ cylinder: [0.0022, 0.016], at: [-0.008, long * y, 0], turn: [0, 0, -90], material: "steel" })),
      ], at: [x, 0, z] })),
      each([-1, 1], s => ({ parts: [{ tube: [[0, 0, 0], [0, 0.02, s * 0.006], [0, 0.034, s * 0.018], [0, 0.056, s * 0.021], [0, 0.066, s * 0.011], [0, 0.056, s * 0.002], [0, 0.034, s * 0.003], [0, 0.02, s * 0.006]], radius: 0.0036, material: handle }], at: [-0.026, 0, -0.02] })),
    ], at: [0, 0.172, -0.045], turn: [0, -lean, 0] },
  ],
})
