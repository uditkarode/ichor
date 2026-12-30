import { each, model } from "ichor"

const [w, h, d] = [0.235, 0.135, 0.21]
const shell = { of: "plastic", color: "#17181a", rough: 0.24 } as const

export default model({
  size: [w, h, d],
  hold: { grip: "two_hands", at: [0, 0.05, 0] },
  weight: 1.8,
  made_of: "plastic",
  stands: "floor",
  words: "phone, rotary phone, dial phone, desk phone, old phone",
  parts: [
    // The body rises from the front to the cradle at the back.
    { outline: [[-0.1, 0.008], [0.092, 0.008], [0.092, 0.02], [0.066, 0.064], [0.052, 0.086], [0.012, 0.09], [0.0, 0.082], [-0.086, 0.034], [-0.1, 0.02]], depth: 0.176, corners: 0.012, round: 0.012, at: [0, 0, 0.004], turn: [90, 0, 0], material: shell },
    each([-1, 1], x => each([-1, 1], z => ({ cylinder: [0.01, 0.01], round: 0.002, at: [x * 0.066, 0, z * 0.07 + 0.002], material: "rubber" }))),
    // The dial lies on the slope: numbers, a wheel with ten holes, and a stop.
    { parts: [
      { lathe: [[0.055, 0], [0.055, 0.0042], [0.0525, 0.0058], [0.0505, 0.0042], [0, 0.0042]], round: 0.0008, material: "steel" },
      { cylinder: [0.0503, 0.0006], at: [0, 0.0042, 0], material: { of: "paper", color: "#dcd8ca" } },
      { parts: [
        { outline: Array.from({ length: 40 }, (_, i) => [0.0465 * Math.cos(i * Math.PI / 20), 0.0465 * Math.sin(i * Math.PI / 20)] as const), holes: Array.from({ length: 10 }, (_, k) => {
          const a = (-60 + k * 30) * Math.PI / 180
          return Array.from({ length: 14 }, (_, i) => [0.0355 * Math.cos(a) + 0.0074 * Math.cos(i * Math.PI / 7), 0.0355 * Math.sin(a) + 0.0074 * Math.sin(i * Math.PI / 7)] as const)
        }), depth: 0.0016, round: 0.0004, at: [0, 0, 0], material: { color: "#8f9192", rough: 0.3, metal: true } },
        each(10, k => ({ text: `${(k + 1) % 10}`, height: 0.0072, at: [0.0355 * Math.cos((-60 + (9 - k) * 30) * Math.PI / 180), 0.0355 * Math.sin((-60 + (9 - k) * 30) * Math.PI / 180) - 0.0036, 0.0022], material: { color: "#14161a", rough: 0.7 } })),
      ], at: [0, 0.0072, 0], turn: [0, 90, 0] },
      { lathe: [[0.0195, 0.0078], [0.0195, 0.0092], [0, 0.0092]], material: { of: "paper", color: "#dcd8ca" } },
      { tube: [[-0.054, 0.0045, -0.03], [-0.047, 0.011, -0.022], [-0.037, 0.0108, -0.0165]], radius: 0.0015, flat: 0.4, material: "steel" },
    ], at: [0, 0.0585, -0.042], turn: [0, -29.5, 0] },
    // The cradle, and the receiver that lies across it.
    each([-1, 1], x => each([-1, 1], z => ({ tube: [[x * 0.05, 0.084, 0.056 + z * 0.012], [x * 0.052, 0.1, 0.056 + z * 0.018], [x * 0.053, 0.113, 0.056 + z * 0.026]], radius: [0.007, 0.0055, 0.004], material: shell }))),
    { tube: [[-0.1, 0.098, 0.056], [-0.082, 0.114, 0.056], [-0.05, 0.1225, 0.056], [0.05, 0.1225, 0.056], [0.082, 0.114, 0.056], [0.1, 0.098, 0.056]], radius: [0.012, 0.0135, 0.0105, 0.0105, 0.0135, 0.012], material: shell },
    each([-1, 1], x => ({ parts: [
      { lathe: [[0, 0], [0.019, 0], [0.0225, 0.003], [0.0235, 0.012], [0.02, 0.021], [0.009, 0.0285], [0, 0.029]], round: 0.0012, material: shell },
      each(8, i => ({ cylinder: [0.0013, 0.0006], at: [0.011 * Math.sin(i * Math.PI / 4), -0.0004, 0.011 * Math.cos(i * Math.PI / 4)], material: { color: "#000000", rough: 0.9 } })),
    ], at: [x * 0.094, 0.082, 0.056], turn: [0, 0, x * -14] })),
    // A cord that winds from the receiver to the body.
    { tube: Array.from({ length: 131 }, (_, i) => {
      const t = i / 130
      const a = i * Math.PI / 5
      return [0.098 - 0.014 * Math.sin(t * Math.PI) - 0.022 * t + 0.0045 * Math.cos(a), 0.079 - 0.071 * Math.sin(t * Math.PI / 2) + 0.0046 * Math.max(0, Math.sin(a)) + 0.002, 0.056 + 0.03 * Math.sin(t * Math.PI) - 0.02 * t + 0.0045 * Math.sin(a)] as const
    }), radius: 0.0014, bend: 0.002, material: shell },
  ],
})
