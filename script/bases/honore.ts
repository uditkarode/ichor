import type { Scene } from "../runtime/areas.js"
import { things } from "./honore_things.js"

/**
 * The café Le Merle Bavard in the Rue Saint-Honoré, with its terrace and a piece of the street. The numbers come from the
 * layout in tools/honore.py, tools/honore_night.py, tools/honore_quarter.py and tools/honore_street.py. "cafe" has its x across the front, from the street into the room, and
 * its z along the front. What is west of the front has an x below zero.
 */
export const honore = {
  file: "assets/honore/honore.gltf",
  outside: "town",
  about: "A café in Paris: the bar room behind its glass front, the terrace under the red awning, the sidewalk, the street, a square with trees across from it, and the narrow streets around.",
  start: { at: "sidewalk.south", facing: "terrace" },
  frames: { cafe: { at: [2.45, 0], turn: -2.66 }, next_door: { at: [2.45, 14], turn: -2.66 } },
  areas: {
    // The room behind the glass, with tables, a red bench along the east wall and the counter at the north end.
    bar: {
      frame: "cafe", from: [0, -9.8], to: [7, 5.95], floor: 0, height: 4.3,
      walls: {
        // The painted door to the kitchen, right of the counter.
        north: { thick: 0.05, gap: 0.09, doors: [[5.64, 6.66]] },
        east: { thick: 0.05, gap: 0.09, doors: [[-9.5, -6.75]] },
        south: { thick: 0.05, gap: 0.09 },
        west: { thick: 0.1, gap: 0.08 },
      },
      spots: {
        middle: [3.5, -0.6], north: [6.1, -8.7], east: [5.6, -2.25], south: [3.7, 5.1], west: [0.8, 2.07],
        kitchen_door: [6.15, -9.25], corner: [5.2, 5.2],
      },
    },
    // Where guests stand in front of the counter.
    counter: { frame: "cafe", from: [0.3, -7.95], to: [6.9, -6.4], floor: 0, height: 4.3, part_of: "bar", spots: { middle: [4.5, -7.4], south: [3.6, -7], east: [6.2, -7.4], west: [2.2, -7.5] } },
    // Where the barman works, between the counter and the bottles.
    behind_counter: { frame: "cafe", from: [0.3, -9.32], to: [5.4, -8.63], floor: 0, height: 4.3, part_of: "bar", spots: { middle: [2.4, -9], north: [2.4, -9], east: [5, -9], south: [2.4, -9], west: [0.7, -8.9] } },
    // Under the red awning. The tables and guests are north of its middle.
    terrace: {
      frame: "cafe", from: [-3.85, -9.5], to: [0, 4], floor: 0, height: 3.3,
      walls: { east: { thick: 0.1, gap: 0.1 } },
      spots: { middle: [-1.8, 0.6], north: [-2.7, -8.9], east: [-0.7, 0.6], south: [-1.9, 3.3], west: [-3.3, 0.6], tables: [-1.15, -2.45] },
    },
    // From the curb to the houses, without the terrace.
    sidewalk: {
      from: [-2.8, -12.2], to: [2, 18], floor: 0, without: ["terrace"],
      spots: { middle: [-1.9, 0.6], north: [-1.7, -11.4], east: [1.3, 8], south: [0, 14], west: [-2.4, -1.5] },
    },
    // The road between both curbs. Parked cars stand along its east side, north of the terrace's middle.
    street: {
      from: [-13.3, -22], to: [-3.12, 18], floor: -0.13,
      spots: { middle: [-8.2, -2], north: [-8.2, -20], east: [-4, -1], south: [-8.2, 14], west: [-12.6, -2], behind_cars: [-5.7, -8.3] },
    },
    far_sidewalk: { from: [-17.3, -22], to: [-13.6, 18], floor: 0, spots: { middle: [-15.3, -2], north: [-15.3, -20], east: [-14.4, -2], south: [-15.3, 14], west: [-16.7, -2] } },
    // The road farther south, with parked cars on both sides. Houses close its end.
    south_street: { from: [-13.3, 18], to: [-3.12, 61], floor: -0.13, spots: { middle: [-8.2, 38], north: [-8.2, 19.5], east: [-5.9, 30], south: [-8.2, 59], west: [-10.6, 30] } },
    // The square across from the café, with trees, benches, a kiosk, an advertising column and a drinking fountain.
    square: {
      from: [-39.2, -22.5], to: [-17.4, 14.4], floor: 0,
      spots: {
        middle: [-26, 1.8], north: [-29, -19], east: [-18.4, 2], south: [-28, 11.4], west: [-37.6, 2],
        kiosk: [-19.6, -6.4], column: [-20.4, 8.1], fountain: [-30, -0.9], bench: [-29.3, 6.4], bicycles: [-20.4, -17.8],
      },
    },
    // The rest of the square, up to the houses in the west.
    square_west: { from: [-83, -15.2], to: [-39.4, 14.4], floor: 0, spots: { middle: [-56, -1], north: [-56, -11.4], east: [-43.4, 1.6], south: [-56, 11.4], west: [-76, -1], bench: [-49.5, 6.4] } },
    // The road of the narrow street north of the square. A car is parked at its south side near x = -52.
    lane: { from: [-83, -29.5], to: [-17.6, -26.1], floor: -0.13, spots: { middle: [-40, -28.2], north: [-34, -29], east: [-20, -27.8], south: [-34, -26.7], west: [-76, -27.8] } },
    // The way through the house beside the pharmacy. It ends at iron bars, and a court is behind them.
    passage: { from: [0.2, -24], to: [4.6, -19.1], floor: 0, height: 3.9, spots: { middle: [2.3, -21.5], north: [3.6, -23.2], east: [4.1, -21.5], south: [2.3, -19.8], west: [0.5, -21.5] } },
  },
  doorways: {
    // The glass between two posts of the front that no table is near to, inside or outside.
    entrance: {
      of: "bar", to: "terrace", frame: "cafe", at: [0, 2.065], facing: -90, wide: 0.9, high: 2.1, deep: [0.06, 0.08],
      cut: { material: "#b4b4ae", behind: ["bar", "counter", "behind_counter"] },
    },
  },
  surfaces: {
    "bar.counter": { area: "bar", frame: "cafe", height: 1.11, tops: [[3.35, -8.34]], size: [3.76, 0.62], facing: 180 },
    // Round tables: a square that is in their circle.
    "bar.tables": {
      area: "bar", frame: "cafe", height: 0.73, size: [0.46, 0.46], facing: 180,
      tops: [[1.2, 0.6], [3.3, -3.1], [3.4, 1.9], [1.25, 3.4], [1.2, -1.9], [6.08, 4.4], [6.08, 2.5], [6.08, 0.6], [6.08, -1.3], [6.08, -3.2], [6.08, -5.1], [1.25, -7.05], [1.15, -4.95], [3.05, -5.7]],
    },
    "bar.window_table": { area: "bar", frame: "cafe", height: 0.73, tops: [[1.2, 0.6]], size: [0.46, 0.46], facing: 180 },
    "bar.corner_table": { area: "bar", frame: "cafe", height: 0.73, tops: [[6.08, 4.4]], size: [0.46, 0.46], facing: 270 },
    "bar.bench": { area: "bar", frame: "cafe", height: 0.46, tops: [[6.64, -0.4]], size: [0.38, 11.4], facing: 270 },
    "terrace.tables": {
      area: "terrace", height: 0.73, size: [0.46, 0.46], facing: 180,
      tops: [[-0.74, -2.8], [1.28, -3.9], [-0.72, -4.5], [1.06, -5.2], [-0.78, -5.98], [1.4, -6.45], [0.86, -8.35]],
    },
    // Seats of the benches: the side that looks south.
    "square.benches": { area: "square", height: 0.445, tops: [[-29.3, 5.42], [-29.3, -8.58]], size: [1.8, 0.36], facing: 180 },
    "square_west.benches": { area: "square_west", height: 0.445, tops: [[-49.5, 5.42], [-42.5, 5.42], [-49.5, -6.38]], size: [1.8, 0.36], facing: 180 },
    "square_west.tables": { area: "square_west", height: 0.73, tops: [[-41.47, 12.96], [-40.57, 11.36], [-45.47, -13.04], [-44.47, -11.44]], size: [0.4, 0.4], facing: 180 },
    "terrace.front_table": { area: "terrace", height: 0.73, tops: [[-0.74, -2.8]], size: [0.46, 0.46], facing: 270 },
  },
  things,
  solid: {
    "the house south of the café": { frame: "next_door", from: [-0.4, -8], to: [9.1, 0] },
    "the shop north of the café": { from: [-0.6, -19.2], to: [2.9, -12.2] },
    "the houses behind the café": { from: [23.5, -110], to: [40, -16.5] },
    "the houses at the south end": { from: [2.4, 14], to: [14, 62] },
    "the house with the passage": { from: [-0.6, -44], to: [5, -16.4] },
    "the houses up the street": { from: [-0.6, -110], to: [8, -44] },
    "the houses that end the south street": { from: [-25, 62], to: [11, 71] },
    "the houses west of the south street": { from: [-25, 16], to: [-16.1, 62] },
    "the houses south of the square": { from: [-84, 16], to: [-25, 25] },
    "the houses west of the square": { from: [-93, -33], to: [-84, 25] },
    "the houses north of the narrow street": { from: [-84, -41], to: [-30, -32] },
    "the long house": { from: [-36, -110], to: [-16.1, -35.1] },
    "the small block in the square": { from: [-60.1, -24.6], to: [-39.9, -15.4] },
    "the kiosk": { thing: "square.kiosk", from: [-22.7, -8.3], to: [-20.4, -4.5] },
    "the advertising column": { thing: "square.column", from: [-21.2, 8.8], to: [-19.6, 10.4] },
    "the fountain": { thing: "square.fountain", from: [-30.5, -2.4], to: [-29.5, -1.4] },
  },
  // The planes in the square.
  treeShape: { trunk: 0.35, crown: { from: 2.4, radius: 2.5 } },
} as const satisfies Scene
