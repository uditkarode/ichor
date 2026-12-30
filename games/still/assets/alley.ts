import { base, type FileMaterials } from "ichor"

/** What some parts of the file sound like, by the numbers in their names. */
const parts = (like: NonNullable<FileMaterials[string]["like"]>, ...numbers: number[]): FileMaterials => Object.fromEntries(numbers.map(n => [`alley_part_${n}`, { like }]))

export default base({
  file: "alley/alley.gltf",
  outside: "town",
  materials: {
    ...parts("stone", 0, 1, 6, 7, 10, 14, 16, 89, 90, 100),
    ...parts("brick", 3, 4, 5),
    ...parts("glass", 2, 9, 12, 15, 47, 82, 85),
    ...parts("metal", 8, 11, 13, 17, 18, 19, 20, 22, 27, 28, 37, 38, 39, 40, 41, 42, 44, 45, 46, 49, 50, 59, 60, 61, 63, 64, 65, 66, 67, 69, 71, 72, 73, 75, 76, 77, 79, 80, 81, 84, 91, 93),
    ...parts("wood", 21, 23, 25, 31, 36, 51, 52, 68, 87, 88, 92, 94, 95, 97),
    ...parts("plastic", 26, 29, 30, 33, 34, 35, 48, 54, 57, 58, 78),
    ...parts("ceramic", 53, 55),
    ...parts("rubber", 43, 70),
    // A car below a cover, and a rat.
    ...parts("fabric", 32, 62),
    alley_bulb_74: { like: "glass" }, alley_bulb_83: { like: "glass" }, alley_bulb_86: { like: "glass" },
    alley_floor: { like: "stone" }, alley_walls: { like: "brick" }, alley_house: { like: "brick" }, alley_beyond: { like: "brick" },
  },
  about: "A back alley between brick houses, with a gate at its south end, and a small court with a tree and a painted wall at its north end.",
  start: { at: "alley.south", facing: "north" },
  areas: {
    alley: { from: [-2.1, -5], to: [2, 4.4], floor: 0, spots: { south: [-0.1, 3.7], north: [0, -4.4] } },
    court: { from: [-3.4, -14.1], to: [3.8, -5], floor: 0 },
  },
  credit: "Hidden Alley by Poly Haven, CC0, https://blog.polyhaven.com/hidden-alley/",
})
