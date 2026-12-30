import { each, model } from "ichor"

const [w, h, d] = [0.46, 2.6, 0.09]
const wood = { of: "oak", color: "#a57c4d" } as const

export default model({
  size: [w, h, d],
  weight: 11,
  made_of: "wood",
  stands: "floor",
  climb: "ladder",
  words: "wooden ladder, wood steps",
  parts: [
    // Two rails that come together a little at the top, rungs with their ends in them, and iron rods below two of them.
    each([-1, 1], x => [
      { outline: [[0, 0], [0.034, 0], [0.018, h], [-0.012, h]].map(([a, b]) => [x * (0.194 + a!), b!] as const), depth: 0.075, corners: 0.004, round: 0.006, material: wood },
      { box: [0.042, 0.055, 0.086], round: 0.007, at: [x * 0.2105, 0, 0], material: "rubber" },
    ]),
    each(9, i => {
      const y = 0.24 + i * 0.27
      const wide = 0.205 - y * 0.0055
      return [
        { parts: [{ lathe: [[0.011, -wide], [0.0155, -wide * 0.5], [0.0165, 0], [0.0155, wide * 0.5], [0.011, wide]], round: 0.001, material: wood }], at: [0, y, 0], turn: [0, 0, 90] },
        each([-1, 1], x => ({ cylinder: [0.0085, 0.004], round: 0.0012, at: [x * (wide + 0.0205 - y * 0.0012), y, 0], turn: [0, 0, -90 * x], material: wood })),
      ]
    }),
    each([1, 7], i => [
      { cylinder: [0.004, 0.42], at: [0.21, 0.205 + i * 0.27, 0], turn: [0, 0, 90], material: "steel" },
      each([-1, 1], x => ({ lathe: [[0.0095, 0], [0.0095, 0.0045], [0.004, 0.006], [0.004, 0.009], [0, 0.009]], round: 0.0008, at: [x * (0.223 - i * 0.0032), 0.205 + i * 0.27, 0], turn: [0, 0, -90 * x], material: "steel" })),
    ]),
  ],
})
