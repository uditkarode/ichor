import type { Scene } from "../runtime/areas.js"
import { things } from "./bistro_things.js"

/**
 * The bistro Le Petit Coin at the corner of a small square, with its dining room, bar and terraces, and the streets around
 * it. The numbers are measured from the scene. Each frame is turned like the houses along it.
 */
export const bistro = {
  file: "assets/bistro/bistro.gltf",
  outside: "town",
  about: "A bistro on a cobbled square: its dining room and bar, a terrace on each side of its corner door, and the streets that lead away.",
  start: { at: "square.middle", facing: "dining_room.entrance" },
  frames: { bistro: { at: [0, 0], turn: 28 }, terrace: { at: [0, 0], turn: 21.2 }, north: { at: [0, 0], turn: 38 }, west: { at: [0, 0], turn: -45 } },
  areas: {
    // The red room with tables. The way to the back hall is in its north, between the serving trolley and the bar.
    dining_room: {
      frame: "bistro", from: [-6.3, 7.35], to: [5.95, 15.6], floor: 0.396, height: 3.4,
      walls: { north: { thick: 0.3, gap: 0.06 }, east: { thick: 0.5, gap: 0.12 }, west: { thick: 0.5, gap: 0.2 } },
      spots: { middle: [-3.4, 10.4], north: [-2.6, 8.4], east: [0.75, 11.65], south: [-3.4, 13.9], west: [-4.2, 10.7] },
    },
    // The step in front of the counter and what is behind it.
    bar: {
      frame: "bistro", from: [-1.4, 7.95], to: [5.85, 11.25], floor: 0.518, height: 2.7,
      walls: { north: { thick: 0.9, gap: 0.05 } },
      spots: { middle: [-0.95, 10.65], north: [-0.95, 8.6], east: [0.45, 11.1], south: [-0.6, 11.1], west: [-1.15, 9] },
    },
    behind_bar: { frame: "bistro", from: [0.4, 8], to: [5.7, 9.6], floor: 0.518, height: 2.7, part_of: "bar", walls: { north: { thick: 0.9, gap: 0.05 } }, spots: { east: [5.2, 8.9], west: [0.8, 8.6] } },
    // The way to the toilets, with a painted door on each side.
    back_hall: {
      frame: "bistro", from: [-3.7, 2.85], to: [-1.45, 7.3], floor: 0.396, height: 3.4,
      walls: { north: { thick: 0.4, gap: 0.1 }, east: { thick: 0.22, gap: 0.04, doors: [[3.74, 4.76]] }, west: { thick: 0.35, gap: 0.04 } },
    },
    // Under the long red awning, south of the corner door, between flower boxes and the windows.
    terrace: {
      frame: "terrace", from: [-6, 16.35], to: [5.2, 20.2], floor: 0.232, height: 2.3,
      walls: { north: { thick: 0.3, gap: 0.1 } },
      spots: { middle: [-0.6, 20.1], north: [4.3, 16.9], east: [4.3, 17.6], south: [-5.8, 18], west: [-5.4, 17.3] },
    },
    // The tables below the windows, north of the corner door.
    side_terrace: {
      frame: "bistro", from: [-8.6, 4.9], to: [-6.95, 13.4], floor: 0.232, height: 2.6,
      walls: { east: { thick: 0.5, gap: 0.08 } },
      spots: { middle: [-8.3, 7.85], north: [-8.2, 5], east: [-8.15, 7.85], south: [-8.4, 13.2], west: [-8.4, 10.7] },
    },
    square: { from: [-22.4, 5.6], to: [-14.6, 16], floor: 0.232, spots: { middle: [-18.4, 10], north: [-18.4, 6.4], east: [-15.4, 10.6], south: [-18, 15.2], west: [-21.7, 10] } },
    north_street: { frame: "north", from: [-13, -20], to: [-7.4, 2.4], floor: 0.19, spots: { middle: [-10.3, -9], north: [-10.3, -19], east: [-8, -9], south: [-10.3, 1.4], west: [-12.4, -9] } },
    west_street: { frame: "west", from: [-25.4, -30], to: [-19.9, -7], floor: 0.232, spots: { middle: [-22.8, -18], north: [-22.8, -29], east: [-20.6, -18], south: [-22.8, -8], west: [-24.8, -18] } },
    south_street: { frame: "terrace", from: [-11, 20.8], to: [6.8, 24.6], floor: 0.19, spots: { middle: [-1.5, 22.6], north: [-1.5, 21.4], west: [-10, 22.4], east: [5.4, 22.6], south: [-1.5, 24] } },
    // The vaulted way below the house, from the street to the court.
    archway: { frame: "terrace", from: [6.9, 20.2], to: [17.6, 25.4], floor: 0.2, height: 4 },
    court: { frame: "terrace", from: [17.8, 19.8], to: [33, 26], floor: 0.19, spots: { middle: [24, 22.8], north: [24.3, 21.2], east: [32, 22.8], south: [24, 25.2], west: [19, 22.8] } },
  },
  doorways: {
    // The door at the corner stands open.
    entrance: { of: "dining_room", to: "square", frame: "bistro", at: [-5.35, 15.25], facing: -147, wide: 1.6, high: 2.3, deep: [0.15, 0.15] },
  },
  surfaces: {
    "bar.counter": { area: "bar", frame: "bistro", height: 1.7, tops: [[3.36, 9.97]], size: [4.8, 0.5], facing: 180 },
    "dining_room.tables": { area: "dining_room", frame: "bistro", height: 1.245, tops: [[-1.77, 12.73], [-0.1, 12.73], [1.58, 12.73], [3.3, 12.73], [-5.5, 9.25], [-5.5, 12.2]], size: [0.9, 0.7], facing: 180 },
    "terrace.tables": { area: "terrace", frame: "terrace", height: 1.09, tops: [[-3.56, 16.9], [-0.55, 16.95], [2.4, 17], [-4.65, 18.65], [-2.2, 18.65], [0.75, 18.75], [3.8, 18.8]], size: [0.7, 0.7], facing: 180 },
    "side_terrace.tables": { area: "side_terrace", frame: "bistro", height: 1.09, tops: [[-7.45, 6.4], [-7.5, 9.35], [-7.5, 12.2]], size: [0.7, 0.7], facing: 270 },
  },
  things,
  solid: {
    "the house above the archway": { frame: "terrace", from: [6.7, 4.2], to: [18, 30] },
    "the house north of the bistro": { frame: "north", from: [-6.3, -21.5], to: [-2.5, 6] },
  },
  // Cypresses in pots, and a linden.
  treeShape: { Italian_Cypress: { trunk: 0.07, crown: { from: 1, radius: 0.9 } }, Linden_Tree_Mesh: { trunk: 0.5, crown: { from: 2.1, radius: 6.7 } } },
} as const satisfies Scene
