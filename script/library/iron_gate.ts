import { each, model } from "ichor"

const [w, h] = [1.2, 2]
const iron = "iron"
const bars = 9

export default model({
  size: [w, h, 0.05],
  hinge: "left",
  weight: 50,
  made_of: "metal",
  stands: "floor",
  handle: [-0.46, 0.975, -0.049],
  words: "gate, metal gate, garden gate, prison bars, prison door, iron bars",
  parts: [
    // The frame and its rails.
    each([-1, 1], x => ({ box: [0.036, 1.86, 0.036], round: 0.003, at: [x * (w / 2 - 0.018), 0.04, 0], material: iron })),
    each([0.1, 0.86, 1.04, 1.72], y => ({ box: [w - 0.05, 0.03, 0.022], round: 0.003, at: [0, y, 0], material: iron })),
    // Round bars, with points on top and thicker rings between the rails.
    each(bars, i => {
      const x = (i - (bars - 1) / 2) * ((w - 0.12) / (bars - 1)) * 0.94
      const top = 1.8 + 0.08 * Math.cos((x / w) * Math.PI)
      return [
        { cylinder: [0.0075, top - 0.11], at: [x, 0.11, 0], material: iron },
        { lathe: [[0.0075, 0], [0.013, 0.006], [0.013, 0.012], [0.007, 0.018], [0.006, 0.026], [0.017, 0.045], [0.011, 0.075], [0, 0.115]], at: [x, top - 0.012, 0], oval: 0.5, material: iron },
        { lathe: [[0.0075, 0], [0.012, 0.008], [0.012, 0.014], [0.0075, 0.022]], at: [x, 1.42, 0], material: iron },
      ]
    }),
    // Scrolls between the rails in the middle.
    each(4, i => {
      const x = (i - 1.5) * 0.27
      return each([-1, 1], s => ({
        tube: Array.from({ length: 16 }, (_, k) => {
          const a = k * 0.55, r = 0.066 - k * 0.0037
          return [x + s * (0.066 - Math.cos(a) * r), 0.965 + Math.sin(a) * r, 0] as const
        }),
        radius: 0.012, flat: 0.45, material: iron,
      }))
    }),
    // Balls on the posts, hinges, and a lock with a handle.
    each([-1, 1], x => ({ lathe: [[0.022, 0], [0.022, 0.008], [0.011, 0.014], [0.011, 0.02], [0.022, 0.034], [0.024, 0.045], [0.018, 0.06], [0, 0.066]], at: [x * (w / 2 - 0.018), 1.9, 0], material: iron })),
    each([0.3, 1.55], y => [
      { cylinder: [0.014, 0.09], round: 0.003, at: [w / 2 + 0.008, y, 0], material: iron },
      { box: [0.18, 0.03, 0.006], round: 0.002, at: [w / 2 - 0.09, y + 0.03, -0.02], material: iron },
    ]),
    { box: [0.1, 0.16, 0.044], round: 0.004, at: [-w / 2 + 0.075, 0.87, 0], material: iron },
    each([-1, 1], s => [
      { lathe: [[0.016, 0], [0.016, 0.003], [0.008, 0.006], [0.008, 0.03]], at: [-w / 2 + 0.08, 0.98, s * 0.021], turn: [0, s * 90, 0], material: iron },
      { tube: [[-w / 2 + 0.08, 0.98, s * 0.046], [-w / 2 + 0.12, 0.984, s * 0.05], [-w / 2 + 0.19, 0.968, s * 0.048]], radius: [0.009, 0.008, 0.006], material: iron },
      { lathe: [[0.01, 0], [0.01, 0.002], [0.004, 0.0021], [0.004, -0.006], [0, -0.006]], at: [-w / 2 + 0.08, 0.915, s * 0.022], turn: [0, s * 90, 0], material: "brass" },
    ]),
  ],
})
