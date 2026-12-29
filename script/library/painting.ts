import { each, model, type Color, type Part, type Vec2 } from "ichor"

const [w, h, d] = [0.84, 0.64, 0.045]
const gold = { of: "brass", color: "#9a7634", rough: 0.42 } as const
const front = d / 2 - 0.0185
/** Paint on the canvas: a shape in a color, a hair in front of the one before. */
const paint = (layer: number, color: Color, outline: readonly Vec2[], corners = 0.02): Part => ({ outline, depth: 0.0006, corners, at: [0, 0, front - layer * 0.0004], material: { color, rough: 0.62 } })

export default model({
  size: [w, h, d],
  hold: { grip: "two_hands", at: [0, 0.32, 0] },
  weight: 4,
  made_of: "wood",
  stands: "wall",
  words: "picture, framed picture, art, landscape painting, oil painting, picture frame, seascape",
  parts: [
    // A frame of steps with ornaments at its corners.
    { outline: [[-w / 2, 0], [w / 2, 0], [w / 2, h], [-w / 2, h]], holes: [[[-w / 2 + 0.034, 0.034], [w / 2 - 0.034, 0.034], [w / 2 - 0.034, h - 0.034], [-w / 2 + 0.034, h - 0.034]]], depth: 0.032, corners: 0.002, round: 0.006, at: [0, 0, d / 2 - 0.02], material: gold },
    { outline: [[-w / 2 + 0.016, 0.016], [w / 2 - 0.016, 0.016], [w / 2 - 0.016, h - 0.016], [-w / 2 + 0.016, h - 0.016]], holes: [[[-w / 2 + 0.03, 0.03], [w / 2 - 0.03, 0.03], [w / 2 - 0.03, h - 0.03], [-w / 2 + 0.03, h - 0.03]]], depth: 0.014, round: 0.0045, corners: 0.002, at: [0, 0, d / 2 - 0.037], material: gold },
    { outline: [[-w / 2 + 0.032, 0.032], [w / 2 - 0.032, 0.032], [w / 2 - 0.032, h - 0.032], [-w / 2 + 0.032, h - 0.032]], holes: [[[-w / 2 + 0.057, 0.057], [w / 2 - 0.057, 0.057], [w / 2 - 0.057, h - 0.057], [-w / 2 + 0.057, h - 0.057]]], depth: 0.018, round: 0.004, corners: 0.001, at: [0, 0, d / 2 - 0.0135], material: { color: "#2a1a10", rough: 0.35 } },
    each([-1, 1], x => each([-1, 1], y => ({ parts: [
      each(5, i => ({ parts: [{ ball: [0.013, 0.036, 0.01], at: [0, 0.004, 0], material: gold }], turn: [0, 0, -90 + i * 45] })),
      { ball: [0.016, 0.016, 0.014], at: [0, -0.008, -0.003], material: gold },
    ], at: [x * (w / 2 - 0.022), h / 2 + y * (h / 2 - 0.022), d / 2 - 0.037], turn: [0, 0, y > 0 ? x * 45 : x * 135] }))),
    // A bay in the evening: sky, sun, hills, water, and a boat.
    { box: [w - 0.1, h - 0.1, 0.004], at: [0, 0.05, front + 0.0025], material: { color: "#d9a066", rough: 0.62 } },
    paint(1, "#7f97a8", [[-0.38, 0.5], [-0.2, 0.47], [0.05, 0.49], [0.22, 0.455], [0.38, 0.475], [0.38, 0.592], [-0.38, 0.592]]),
    paint(2, "#a9a7a0", [[-0.38, 0.452], [-0.12, 0.44], [0.1, 0.462], [0.38, 0.43], [0.38, 0.474], [0.22, 0.458], [0.05, 0.488], [-0.2, 0.468], [-0.38, 0.498]]),
    each([[0.052, "#e6b877", 3], [0.036, "#f3d9a0", 4]] as const, ([r, color, layer]) => ({ cylinder: [r, 0.0007], at: [-0.1, 0.368, front - layer * 0.0004], turn: [0, -90, 0], material: { color, rough: 0.62 } })),
    each([[0.2, 0.505, 0.15], [-0.22, 0.43, 0.19], [0.05, 0.425, 0.12], [0.27, 0.41, 0.09]] as const, ([x, y, wide]) => ({ tube: [[x - wide / 2, y, 0], [x - wide * 0.1, y + 0.012, 0], [x + wide / 2, y + 0.002, 0]], radius: [0.002, 0.0105, 0.002], flat: 0.05, at: [0, 0, front - 0.0016], turn: [0, 0, 0], material: { color: "#e9cfa8", rough: 0.62 } })),
    paint(6, "#6d7b86", [[-0.38, 0.3], [0.38, 0.3], [0.38, 0.36], [0.27, 0.392], [0.17, 0.352], [0.06, 0.336], [-0.04, 0.318], [-0.38, 0.312]], 0.05),
    paint(7, "#4c6a78", [[-0.38, 0.05], [0.38, 0.05], [0.38, 0.314], [-0.38, 0.314]], 0.0005),
    paint(8, "#41544b", [[0.38, 0.28], [0.38, 0.345], [0.3, 0.362], [0.2, 0.335], [0.1, 0.306], [0.04, 0.296], [0.18, 0.286]], 0.02),
    paint(8, "#3a4d45", [[-0.38, 0.262], [-0.23, 0.276], [-0.19, 0.29], [-0.27, 0.334], [-0.33, 0.35], [-0.38, 0.342]], 0.02),
    // Light on the water, in strokes.
    each(26, i => {
      const y = 0.302 - i * 0.0088
      const wide = 0.022 + i * 0.0042 + Math.sin(i * 5.3) * 0.016
      return { box: [wide, 0.0034, 0.0008], round: 0.0004, at: [-0.1 + Math.sin(i * 2.9) * (0.008 + i * 0.0016), y, front - 0.0036], turn: [0, 0, Math.sin(i * 7) * 1.5], material: { color: i % 3 === 0 ? "#f0d09a" : "#dba970", rough: 0.55 } }
    }),
    each(34, i => ({ box: [0.03 + (i * 7 % 5) * 0.011, 0.0028, 0.0007], round: 0.0003, at: [Math.sin(i * 12.9) * 0.33, 0.07 + (i * 37 % 100) * 0.0021, front - 0.0033], material: { color: i % 2 === 0 ? "#6b8a94" : "#35505e", rough: 0.55 } })),
    { parts: [
      { outline: [[-0.058, 0.024], [-0.04, 0.002], [0.036, 0], [0.066, 0.026], [0.03, 0.019], [-0.03, 0.018]], depth: 0.0008, corners: 0.004, material: { color: "#2b1b14", rough: 0.6 } },
      { box: [0.0028, 0.125, 0.0008], at: [-0.002, 0.016, 0], material: { color: "#2b1b14", rough: 0.6 } },
      { outline: [[0.003, 0.03], [0.052, 0.036], [0.032, 0.09], [0.003, 0.138]], depth: 0.0008, corners: 0.004, material: { color: "#e8dcc4", rough: 0.6 } },
      { outline: [[-0.006, 0.032], [-0.006, 0.12], [-0.026, 0.07], [-0.044, 0.034]], depth: 0.0008, corners: 0.004, material: { color: "#c98d57", rough: 0.6 } },
      each(5, i => ({ box: [0.09 - i * 0.012, 0.003, 0.0006], round: 0.0003, at: [0.004 + Math.sin(i * 4) * 0.008, -0.012 - i * 0.009, 0], material: { color: "#2a3b44", rough: 0.55 } })),
    ], at: [0.16, 0.172, front - 0.004] },
    paint(9, "#23302a", [[-0.38, 0.05], [0.02, 0.05], [-0.09, 0.076], [-0.2, 0.098], [-0.28, 0.13], [-0.38, 0.142]], 0.02),
    each(16, i => ({ tube: [[0, 0, 0], [Math.sin(i * 3.3) * 0.006, 0.026, 0], [Math.sin(i * 3.3) * 0.016, 0.046 + (i * 5 % 4) * 0.007, 0]], radius: [0.0016, 0.0013, 0.0004], flat: 0.3, at: [0.368 - i * 0.0215 - 0.36, 0.055 + Math.max(0, i - 4) * 0.0066, front - 0.0042], material: { color: i % 3 === 0 ? "#5d6b3a" : "#2f4030", rough: 0.6 } })),
  ],
})
