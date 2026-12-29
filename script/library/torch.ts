import { each, model } from "ichor"

const iron = { of: "iron", color: "#33363a", rough: 0.55 } as const

export default model({
  size: [0.1, 0.605, 0.105],
  hold: { grip: "around", at: [0, 0.12, 0], thumb: "top", thick: 0.035 },
  weight: 0.8,
  made_of: "wood",
  stands: "floor",
  words: "burning torch, fire torch, flaming torch, wall torch, medieval torch",
  parts: [
    // A shaft of wood that gets wider, wound with cloth, in a basket of iron.
    { lathe: [[0.0125, 0], [0.0155, 0.004], [0.0165, 0.02], [0.0148, 0.12], [0.0165, 0.24], [0.0205, 0.36], [0.022, 0.37]], round: 0.002, material: { of: "oak", color: "#5c3d22" } },
    each(5, i => ({ parts: [{ ring: [0.0162, 0.0024], at: [0, 0.1 + i * 0.0085, 0], material: { of: "leather", color: "#2e1d12" } }], turn: [i * 70, 0, 0] })),
    { lathe: [[0.0175, 0.335], [0.0285, 0.35], [0.031, 0.372], [0.0285, 0.395], [0.032, 0.412], [0.0275, 0.432], [0.0225, 0.45], [0, 0.456]], material: { of: "cloth", color: "#1c1410" } },
    each(4, i => ({ parts: [{ ring: [0.0295, 0.0035], at: [0, 0.357 + i * 0.021, 0], turn: [0, i % 2 === 0 ? 7 : -6, 0], material: { of: "cloth", color: "#3b2b1d" } }], turn: [i * 80, 0, 0] })),
    { ring: [0.0215, 0.0032], at: [0, 0.327, 0], material: iron },
    { ring: [0.047, 0.0026], at: [0, 0.412, 0], material: iron },
    each(6, i => ({ parts: [{ tube: [[0, 0.326, -0.022], [0, 0.352, -0.037], [0, 0.41, -0.0475], [0, 0.44, -0.0515], [0, 0.45, -0.0475]], radius: [0.0034, 0.0032, 0.003, 0.0026, 0.0014], material: iron }], turn: [i * 60, 0, 0] })),
    // Tongues of fire, the hottest in the middle.
    { lathe: [[0.012, 0.43], [0.0225, 0.45], [0.0235, 0.475], [0.016, 0.51], [0.007, 0.54], [0, 0.565]], material: { color: "#ffb347", glow: 42000 } },
    each([[20, 0.012, 9, 0.17], [95, 0.021, 16, 0.105], [165, 0.017, 7, 0.145], [250, 0.02, 18, 0.12], [325, 0.019, 5, 0.09]] as const, ([a, out, lean, long]) => ({ parts: [
      { tube: [[0, 0.436, -out], [0, 0.436 + long * 0.25, -out - 0.008], [0, 0.436 + long * 0.55, -out - 0.004 - lean * 0.0004], [0, 0.436 + long * 0.8, -out + 0.004], [0, 0.436 + long, -out + 0.001]], radius: [0.008, 0.0125, 0.0095, 0.0045, 0.0004], material: { color: "#ff7a1c", glow: 20000 } },
    ], turn: [a, 0, 0] })),
  ],
})
