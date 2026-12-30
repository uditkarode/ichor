import { each, model } from "ichor"

const [w, h, d] = [0.56, 0.44, 0.155]
const shell = { of: "plastic", color: "#1d1f21", rough: 0.45 } as const

export default model({
  size: [w, h, d],
  hold: { grip: "two_hands", at: [0, 0.2, 0] },
  weight: 5,
  made_of: "plastic",
  stands: "floor",
  words: "computer screen, computer monitor, display, flat screen, television, terminal",
  parts: [{ parts: [
    // The foot, the neck, and the shell behind the screen.
    { outline: [[-0.12, -0.075], [0.12, -0.075], [0.12, 0.075], [-0.12, 0.075]], depth: 0.012, corners: 0.03, round: 0.003, at: [0, 0.006, 0.02], turn: [0, 90, 0], material: shell },
    { box: [0.06, 0.2, 0.022], round: 0.008, at: [0, 0.008, 0.052], turn: [0, -4, 0], material: shell },
    { box: [w - 0.012, 0.328, 0.02], round: 0.006, at: [0, 0.11, 0.004], material: shell },
    { box: [0.34, 0.2, 0.03], round: 0.012, at: [0, 0.16, 0.022], material: shell },
    { outline: [[-w / 2, 0.106], [w / 2, 0.106], [w / 2, h], [-w / 2, h]], holes: [[[-w / 2 + 0.009, 0.128], [w / 2 - 0.009, 0.128], [w / 2 - 0.009, h - 0.009], [-w / 2 + 0.009, h - 0.009]]], depth: 0.012, corners: 0.005, round: 0.002, at: [0, 0, -0.008], material: shell },
    // The picture: a desktop with windows.
    { box: [w - 0.017, 0.304, 0.002], at: [0, 0.1275, -0.0085], material: { color: "#28506e", rough: 0.15, glow: 260 } },
    { parts: [
      { box: [w - 0.018, 0.012, 0.0006], at: [0, 0.128, 0], material: { color: "#10161c", rough: 0.2, glow: 60 } },
      { box: [0.29, 0.21, 0.0006], round: 0.0002, at: [0.075, 0.172, 0], material: { color: "#dfe3e6", rough: 0.2, glow: 420 } },
      { box: [0.29, 0.013, 0.0008], at: [0.075, 0.369, 0], material: { color: "#8a98a5", rough: 0.2, glow: 200 } },
      each(12, i => ({ box: [0.25 - (i * 31 % 7) * 0.02, 0.0042, 0.0008], at: [0.2 - (0.25 - (i * 31 % 7) * 0.02) / 2, 0.349 - i * 0.0142, 0], material: { color: "#3a4650", rough: 0.2, glow: 40 } })),
      { box: [0.18, 0.13, 0.0012], at: [-0.155, 0.15, 0], material: { color: "#0a120c", rough: 0.2, glow: 12 } },
      { box: [0.18, 0.012, 0.0014], at: [-0.155, 0.269, 0], material: { color: "#39434c", rough: 0.2, glow: 90 } },
      each(8, i => ({ box: [0.05 + (i * 5 % 6) * 0.016, 0.0036, 0.0014], at: [-0.071 - (0.05 + (i * 5 % 6) * 0.016) / 2, 0.255 - i * 0.0125, 0], material: { color: "#66e08a", rough: 0.2, glow: 300 } })),
    ], at: [0, 0, -0.0098] },
    { cylinder: [0.0022, 0.001], at: [-w / 2 + 0.02, 0.1165, -0.0138], turn: [0, -90, 0], material: { color: "#7fd0ff", glow: 2200 } },
    each(4, i => ({ box: [0.012, 0.0025, 0.002], round: 0.0008, at: [-w / 2 + 0.045 + i * 0.018, 0.1155, -0.0135], material: { of: "plastic", color: "#4a4e52", rough: 0.4 } })),
    { tube: [[0.02, 0.2, 0.034], [0.03, 0.12, 0.09], [0.05, 0.02, 0.085], [0.07, 0.0035, 0.096]], radius: 0.003, material: "rubber" },
  ], at: [0, 0, -0.0217] }],
})
