import { each, model } from "ichor"

const stone = { of: "plaster", color: "#cfcabd" } as const
const base = { of: "concrete", color: "#8f897c" } as const

export default model({
  size: [0.5, 1.72, 0.5],
  weight: 180,
  made_of: "stone",
  stands: "floor",
  words: "bust, sculpture, marble bust, marble statue, monument",
  parts: [
    // A pedestal with moldings and a plate with a name.
    { box: [0.5, 0.09, 0.5], round: 0.006, material: base },
    { box: [0.44, 0.04, 0.44], round: 0.018, at: [0, 0.088, 0], material: base },
    { box: [0.37, 0.8, 0.37], round: 0.006, at: [0, 0.12, 0], material: base },
    { box: [0.41, 0.03, 0.41], round: 0.013, at: [0, 0.9, 0], material: base },
    { box: [0.46, 0.05, 0.46], round: 0.008, at: [0, 0.925, 0], material: base },
    { box: [0.2, 0.075, 0.004], round: 0.0015, at: [0, 0.56, -0.1865], material: "brass" },
    { text: "AVGVSTVS", height: 0.02, at: [0, 0.5875, -0.1884], material: { color: "#1c140a", rough: 0.6 } },
    // A round foot, and the bust: chest with folds, neck and head.
    { lathe: [[0.095, 0.975], [0.1, 0.98], [0.1, 0.995], [0.085, 1.005], [0.055, 1.03], [0.05, 1.055], [0.065, 1.075], [0.08, 1.085]], material: stone },
    { lathe: [[0.03, 1.07], [0.085, 1.085], [0.135, 1.13], [0.17, 1.2], [0.182, 1.255], [0.168, 1.3], [0.12, 1.335], [0.075, 1.355], [0.06, 1.37], [0, 1.37]], oval: 0.62, material: stone },
    { lathe: [[0.075, 1.33], [0.061, 1.36], [0.056, 1.4], [0.058, 1.44], [0.05, 1.47]], oval: 1.05, at: [0, 0, 0.004], material: stone },
    each([[0.17, 1.29, 0.05, 1.12, 0.012], [0.14, 1.318, -0.02, 1.105, 0.013], [0.1, 1.335, -0.075, 1.12, 0.012], [0.055, 1.34, -0.12, 1.16, 0.011]] as const, ([x, y, to, low, r]) => ({ tube: [[x, y, -0.02], [x * 0.92 - 0.01, y - 0.035, -0.078], [(x + to) / 2, (y + low) / 2 - 0.005, -0.113], [to, low, -0.068]], radius: [r * 0.6, r, r, r * 0.6], material: stone })),
    { parts: [
      { ball: [0.158, 0.215, 0.19], at: [0, 0.045, 0.012], material: stone },
      { ball: [0.126, 0.15, 0.14], at: [0, 0.004, -0.014], material: stone },
      { ball: [0.05, 0.04, 0.044], at: [0, 0.0, -0.074], material: stone },
      // The face: brow, nose, eyes, lips and ears.
      { tube: [[0.05, 0.134, -0.066], [0.026, 0.1445, -0.0855], [0, 0.139, -0.0885], [-0.026, 0.1445, -0.0855], [-0.05, 0.134, -0.066]], radius: [0.004, 0.0075, 0.0065, 0.0075, 0.004], material: stone },
      { tube: [[0, 0.143, -0.088], [0, 0.12, -0.0965], [0, 0.0985, -0.1055], [0, 0.0915, -0.0925]], radius: [0.0068, 0.0076, 0.0098, 0.0075], material: stone },
      each([-1, 1], x => [
        { ball: 0.0085, at: [x * 0.0105, 0.0885, -0.0925], material: stone },
        { ball: [0.03, 0.0215, 0.022], at: [x * 0.029, 0.1155, -0.077], material: stone },
        { tube: [[x * 0.014, 0.1265, -0.0805], [x * 0.029, 0.1325, -0.0855], [x * 0.045, 0.1255, -0.0735]], radius: [0.002, 0.0032, 0.002], material: stone },
        { ball: [0.046, 0.05, 0.034], at: [x * 0.036, 0.065, -0.066], material: stone },
        { tube: [[x * 0.0755, 0.095, 0.005], [x * 0.084, 0.108, 0.013], [x * 0.0865, 0.13, 0.017], [x * 0.0815, 0.139, 0.009], [x * 0.0765, 0.128, 0.0]], radius: [0.006, 0.0055, 0.006, 0.0055, 0.004], material: stone },
      ]),
      { tube: [[0.022, 0.069, -0.0795], [0.008, 0.074, -0.0925], [0, 0.0725, -0.0935], [-0.008, 0.074, -0.0925], [-0.022, 0.069, -0.0795]], radius: [0.0022, 0.0055, 0.005, 0.0055, 0.0022], material: stone },
      { tube: [[0.02, 0.0675, -0.08], [0, 0.062, -0.0915], [-0.02, 0.0675, -0.08]], radius: [0.0022, 0.0066, 0.0022], material: stone },
      // Curls in rows over the head.
      each([[0.158, 0.071, 11, -0.0], [0.184, 0.079, 13, 0.006], [0.212, 0.075, 12, 0.012], [0.238, 0.057, 9, 0.014], [0.256, 0.03, 5, 0.014]] as const, ([y, r, count, z], row) => each(count * 2, i => {
        const a = i * Math.PI / count + row * 0.4
        const front = Math.cos(a)
        return front > 0.35 && row === 0 ? [] : { ball: [0.034, 0.026, 0.032], at: [Math.sin(a) * r, y - 0.012 + Math.sin(i * 5.1) * 0.003, -front * r * 1.18 + z], turn: [i * 40, 20, 0], material: stone }
      })),
      each([0.132, 0.106, 0.082], (y, row) => each(9, i => ({ ball: [0.032, 0.03, 0.03], at: [Math.sin((i - 4) * 0.31) * (0.074 - row * 0.006), y, Math.cos((i - 4) * 0.31) * (0.09 - row * 0.008) + 0.014], material: stone }))),
    ], at: [0, 1.44, 0], turn: [14, 3, 0] },
  ],
})
