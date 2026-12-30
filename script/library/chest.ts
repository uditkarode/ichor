import { each, model } from "ichor"

const [w, h, d] = [0.8, 0.56, 0.5]
const low = 0.33
const half = d / 2 - 0.02
const wood = { of: "oak", color: "#6e4524", rough: 0.55 } as const
/** One of eight boards that follow the lid. */
const arc = (i: number, r: number): (readonly [number, number])[] => Array.from({ length: 5 }, (_, k) => { const a = ((i + 0.01 + k * 0.245) * Math.PI) / 8; return [Math.cos(a) * r, Math.sin(a) * r * 0.82] as const })
/** The outline of the lid from the side: a bow from the front to the back. */
const bow = (r: number, flat = 0.82): (readonly [number, number])[] => Array.from({ length: 13 }, (_, i) => [Math.cos((i * Math.PI) / 12) * r, Math.sin((i * Math.PI) / 12) * r * flat] as const)

export default model({
  size: [w, h, d],
  hold: { grip: "two_hands", at: [0, 0.2, 0] },
  weight: 25,
  made_of: "wood",
  stands: "floor",
  words: "treasure chest, wooden chest, coffer, trunk, pirate chest",
  parts: [
    // The box, out of boards.
    each([-1, 1], z => each(3, i => ({ box: [w - 0.04, low / 3 - 0.0015, 0.02], round: 0.002, at: [0, 0.02 + i * ((low - 0.02) / 3), z * (half - 0.01)], grain: "x", material: wood }))),
    each([-1, 1], x => each(3, i => ({ box: [0.02, low / 3 - 0.0015, d - 0.08], round: 0.002, at: [x * (w / 2 - 0.031), 0.02 + i * ((low - 0.02) / 3), 0], grain: "z", material: wood }))),
    { box: [w - 0.05, low - 0.03, d - 0.07], at: [0, 0.022, 0], material: { color: "#160d06", rough: 0.9 } },
    { box: [w, 0.035, d], round: 0.006, grain: "x", material: wood },
    // The lid is of long boards over two half round ends.
    each([-1, 1], x => ({ outline: bow(half - 0.004), depth: 0.022, round: 0.002, at: [x * (w / 2 - 0.032), low + 0.004, 0], turn: [90, 0, 0], grain: "x", material: wood })),
    each(8, i => ({
      outline: [...arc(i, half + 0.002), ...arc(i, half - 0.018).reverse()], depth: w - 0.02, round: 0.002,
      at: [0, low + 0.004, 0], turn: [90, 0, 0], material: wood,
    })),
    // Bands of iron over the lid and down the front and the back, with rivets.
    each([-0.3, 0, 0.3], x => [
      { tube: [[x, low + 0.006, -half - 0.003], ...bow(half + 0.004).slice().reverse().map(([z, y]) => [x, low + 0.006 + y, z] as const), [x, low + 0.006, half + 0.003]], radius: 0.021, flat: 0.15, material: "iron" },
      each([-1, 1], z => ({ box: [0.042, low - 0.03, 0.005], round: 0.0015, at: [x, 0.028, z * (half + 0.0015)], material: "iron" })),
      each([-1, 1], z => each([0.07, 0.17, 0.27], y => ({ ball: [0.013, 0.013, 0.009], at: [x, y, z * (half + 0.004)], material: "iron" }))),
      each([20, 55, 90, 125, 160], a => ({ ball: [0.013, 0.009, 0.013], at: [x, low + 0.003 + Math.sin((a * Math.PI) / 180) * (half + 0.008) * 0.82, -Math.cos((a * Math.PI) / 180) * (half + 0.008)], material: "iron" })),
    ]),
    each([-1, 1], x => each([-1, 1], z => ({ outline: [[0, 0], [0.06, 0], [0.06, 0.012], [0.012, 0.06], [0, 0.06]], depth: 0.005, round: 0.0015, at: [x * (w / 2 - 0.02), 0.036, z * (half + 0.0015)], turn: [x > 0 ? 180 : 0, 0, 0], material: "iron" }))),
    // The lock, and a handle on each side.
    { outline: [[-0.045, -0.05], [0.045, -0.05], [0.055, 0.02], [0.04, 0.045], [-0.04, 0.045], [-0.055, 0.02]], holes: [[[-0.004, -0.026], [0.004, -0.026], [0.0045, -0.006], [0.0085, 0.002], [0, 0.011], [-0.0085, 0.002], [-0.0045, -0.006]]], depth: 0.009, corners: 0.006, round: 0.002, at: [0, low - 0.075, -half - 0.008], material: "brass" },
    { box: [0.024, 0.045, 0.002], at: [0, low - 0.105, -half - 0.0055], material: { color: "#050403" } },
    { tube: [[0, low + 0.03, -half - 0.006], [0, low - 0.012, -half - 0.017], [0, low - 0.035, -half - 0.013]], radius: 0.017, flat: 0.28, material: "brass" },
    each([-1, 1], x => [
      each([-1, 1], z => ({ lathe: [[0.02, 0], [0.018, 0.004], [0.008, 0.006], [0.008, 0.02]], at: [x * (w / 2 - 0.021), 0.23, z * 0.055], turn: [0, 0, -90 * x], material: "iron" })),
      { tube: [[x * (w / 2 - 0.006), 0.23, -0.062], [x * (w / 2 + 0.006), 0.165, -0.05], [x * (w / 2 + 0.006), 0.165, 0.05], [x * (w / 2 - 0.006), 0.23, 0.062]], radius: [0.006, 0.0075, 0.0075, 0.006], bend: 0.03, material: "iron" },
    ]),
  ],
})
