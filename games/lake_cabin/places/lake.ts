import { place, put, room } from "ichor"

export default place({
  look: { from: "golden", sun: { height: 9, heading: 305 }, wind: 3, clouds: 0.35 },
  land: {
    size: 180, rough: 2.5, seed: 4, beyond: "hills",
    features: {
      ridge: { is: "hill", at: [-52, -48], wide: 90, high: 15 },
      rise: { is: "hill", at: [62, 38], wide: 70, high: 8 },
      lake: { is: "lake", at: [22, -26], wide: 74, deep: 4 },
      yard: { is: "level", at: [-14, 22], wide: 11 },
      beach: { is: "patch", at: [4, 14], wide: 13, of: "sand" },
      trail: { is: "path", along: [[-40, 78], [-24, 58], [-22, 42], [-15, 30]] },
      shore_path: { is: "path", along: [[-9, 21], [-5, 19.5], [-1.5, 17]], wide: 1.2 },
      fence: { is: "fence", along: [[-24, 14], [-24, 31], [-18, 33]] },
      wall: { is: "wall", along: [[-50, 52], [-34, 50], [-28, 53]] },
    },
    plants: {
      grass: { grow: "grass" },
      meadow: { grow: "tall_grass", every: 0.5, groups: 0.7, away_from: { yard: 2 } },
      blossoms: { grow: "flowers", every: 1.0, groups: 0.8 },
      wood: { grow: "spruce", in: "ridge", every: 5.5, size: [0.6, 1.2], groups: 0.3 },
      pines: { grow: "pine", every: 13, groups: 0.6, size: [0.7, 1.2], away_from: { yard: 6, beach: 4 } },
      birches: { grow: "birch", every: 10, groups: 0.65, away_from: { yard: 5, beach: 3 } },
      bushes: { grow: "bush", every: 6, groups: 0.7, away_from: { yard: 3, beach: 3 } },
      reeds: { grow: "reeds", in: "lake", groups: 0.7 },
      rocks: { grow: "rocks", every: 13, groups: 0.5, away_from: { yard: 3 } },
      stones: { grow: "stones", every: 1.4, groups: 0.6 },
    },
  },
  areas: { cabin: room("5x4 m", { door_to: "yard", windows: ["north", "east"], walls: "pine", ceiling: "pine", light: 60 }) },
  things: {
    table: put("table", { in: "cabin", against: "west" }),
    chair: put("chair", { in: "cabin", next_to: "table" }),
    bed: put("bed", { in: "cabin", corner: "north_east" }),
    note: put("note", { on: "table" }),
    bench: put("bench", { in: "yard", facing: "lake" }),
    lantern: put("lantern", { at: "lake.west" }),
  },
  start: { at: "trail.end", facing: "lake" },
  goal: ({ player, world }) => player.has("lantern") && world.isIn(player, "cabin"),
  on: {
    tick({ world }) {
      // The sun goes down in four minutes, and stays below the horizon.
      const height = Math.max(9 - world.time * 0.06, -8)
      world.look({ sun: { height, heading: 305 + world.time * 0.04 } })
    },
    enter({ who, area, world, player }) {
      if (area !== "lake" || !who.is_player || world.state.cold) return
      world.state.cold = true
      player.hint("The water is cold.")
    },
  },
})
