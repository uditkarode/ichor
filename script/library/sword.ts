import { each, model } from "ichor"

const steel = { color: "#b4b7b9", rough: 0.16, metal: true } as const
const guard = { of: "iron", color: "#6e6a60", rough: 0.4 } as const

export default model({
  size: [0.21, 0.03, 1.04],
  hold: { grip: "blade", at: [0, 0.0145, 0.34], thick: 0.028 },
  weight: 1.3,
  made_of: "metal",
  stands: "floor",
  body: "thin",
  words: "longsword, knight sword, steel sword, blade",
  parts: [
    // It lies on its side with the point to the front.
    { parts: [
      each([-1, 1], x => ({ outline: [[0, -0.525], [0.013, -0.49], [0.0195, -0.42], [0.0245, 0.245], [0, 0.245]].map(([a, b]) => [x * a!, b!] as const), depth: 0.0032, round: 0.0014, corners: 0.001, turn: [0, 0, 0], material: steel })),
      { outline: [[0, -0.36], [0.0052, -0.33], [0.0072, 0.243], [-0.0072, 0.243], [-0.0052, -0.33]], depth: 0.0042, round: 0.0014, corners: 0.001, material: { color: "#8d9092", rough: 0.3, metal: true } },
      // The guard, a grip wound with leather, and the pommel.
      { tube: [[-0.1, 0.232, 0], [-0.07, 0.246, 0], [0, 0.25, 0], [0.07, 0.246, 0], [0.1, 0.232, 0]], radius: [0.0115, 0.0085, 0.0125, 0.0085, 0.0115], flat: 0.78, material: guard },
      each([-1, 1], x => ({ ball: [0.022, 0.022, 0.018], at: [x * 0.094, 0.219, 0], material: guard })),
      { lathe: [[0.0115, 0.255], [0.0135, 0.275], [0.0145, 0.35], [0.0125, 0.425], [0.011, 0.452]], oval: 0.82, material: { of: "leather", color: "#2e1a10" } },
      each(14, i => ({ ring: [0.0128 + Math.sin(i / 13 * Math.PI) * 0.0016, 0.0016], at: [0, 0.267 + i * 0.0135, 0], turn: [0, 0, 12], material: { of: "leather", color: "#42271a" } })),
      { lathe: [[0.008, 0.447], [0.012, 0.45], [0.012, 0.456], [0.008, 0.459]], round: 0.0008, material: "brass" },
      { parts: [{ lathe: [[0.012, 0], [0.0215, 0.003], [0.0245, 0.0085], [0.0245, 0.0135], [0.0215, 0.019], [0.012, 0.022]], round: 0.0012, material: guard }, { lathe: [[0.0095, 0.0215], [0.0085, 0.0235], [0, 0.0245]], material: { color: "#7c1712", rough: 0.12 } }], at: [0, 0.4815, 0.011], turn: [0, -90, 0] },
      { cylinder: [0.005, 0.02], round: 0.0015, at: [0, 0.503, 0], material: "brass" },
    ], at: [0, 0.0145, 0], turn: [0, 90, 0] },
  ],
})
