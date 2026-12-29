import { each, model } from "ichor"

const leaf = { color: "#2f5326", rough: 0.42 } as const
const young = { color: "#4d7430", rough: 0.42 } as const
const bark = { color: "#6d5236", rough: 0.8 } as const
/** Leaves by their turn, the height that they grow from, their length and how far they lean out. */
const leaves = Array.from({ length: 34 }, (_, i) => {
  const t = i / 33
  return { a: i * 137.5, y: 0.42 + t * 0.52, long: 0.3 - t * 0.13 + Math.sin(i * 2.7) * 0.03, out: 0.92 - t * 0.62 + Math.sin(i * 4.1) * 0.08, wide: 0.03 - t * 0.008, young: i > 25 }
})

export default model({
  size: [0.55, 1.065, 0.6],
  hold: { grip: "two_hands", at: [0, 0.2, 0] },
  weight: 7,
  made_of: "ceramic",
  stands: "floor",
  words: "plant, pot plant, houseplant, green plant, office plant, ficus",
  parts: [
    // A pot of clay on its dish, with soil in it.
    { lathe: [[0.13, 0], [0.142, 0.004], [0.15, 0.022], [0.146, 0.024], [0.136, 0.01], [0, 0.009]], round: 0.0015, material: { of: "brick", color: "#9a5636", rough: 0.75 } },
    { lathe: [[0.098, 0.01], [0.104, 0.013], [0.138, 0.225], [0.15, 0.227], [0.154, 0.272], [0.151, 0.276], [0.142, 0.275], [0.14, 0.255], [0, 0.255]], round: 0.002, material: { color: "#9a5636", rough: 0.72 } },
    { lathe: [[0.141, 0.246], [0.12, 0.254], [0.06, 0.252], [0, 0.262]], material: { color: "#1d130c", rough: 0.95 } },
    each(26, i => ({ ball: [0.016, 0.012, 0.014], at: [Math.sin(i * 2.4) * 0.024 * Math.sqrt(i), 0.248, Math.cos(i * 2.4) * 0.024 * Math.sqrt(i)], turn: [i * 50, 0, 0], material: { color: i % 5 === 0 ? "#5a4a38" : "#24170e", rough: 0.95 } })),
    // Two stems that wind around each other.
    each([0, 1], s => ({ tube: Array.from({ length: 9 }, (_, i) => [Math.sin(i * 0.85 + s * Math.PI) * 0.017 * (1 - i * 0.04), 0.24 + i * 0.086, Math.cos(i * 0.85 + s * Math.PI) * 0.017 * (1 - i * 0.04)] as const), radius: [0.013, 0.0115, 0.0105, 0.0095, 0.0085, 0.0075, 0.0065, 0.005, 0.003], material: bark })),
    each(leaves, l => ({
      parts: [
        { tube: [[0, 0, -0.006], [0, l.long * (1 - l.out) * 0.3, -l.long * 0.16], [0, l.long * (1 - l.out) * 0.55, -l.long * 0.34]], radius: 0.0021, material: l.young ? young : { color: "#4d5a2a", rough: 0.6 } },
        { tube: [
          [0, l.long * (1 - l.out) * 0.55, -l.long * 0.34],
          [0, l.long * (1 - l.out) * 0.8, -l.long * 0.5],
          [0, l.long * (1 - l.out) * 0.9, -l.long * 0.7],
          [0, l.long * (1 - l.out) * 0.72 - l.long * 0.05, -l.long * 0.9],
          [0, l.long * (1 - l.out) * 0.4 - l.long * 0.16, -l.long * 1.02],
        ], radius: [0.003, l.wide * 0.92, l.wide, l.wide * 0.62, 0.0008], flat: 0.045, material: l.young ? young : leaf },
        { tube: [
          [0, l.long * (1 - l.out) * 0.55 + 0.001, -l.long * 0.34],
          [0, l.long * (1 - l.out) * 0.8 + 0.0016, -l.long * 0.5],
          [0, l.long * (1 - l.out) * 0.9 + 0.0016, -l.long * 0.7],
          [0, l.long * (1 - l.out) * 0.72 - l.long * 0.05 + 0.0012, -l.long * 0.9],
        ], radius: 0.0011, material: { color: "#7a9450", rough: 0.5 } },
      ],
      at: [0, l.y, 0], turn: [l.a, 0, 0],
    })),
  ],
})
