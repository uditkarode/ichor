import { place, put, room } from "ichor"

export default place({
  base: "honore",
  look: "golden",
  without: ["square.kiosk"],
  areas: {
    shop: room("8x6 m", {
      at: [-24, 1], turn: 0,
      door_to: { to: "square", side: "east", high: 2.06 },
      windows: [{ side: "east", wide: 3.4, high: 2, low: 0.45 }, "south"],
      walls: "#e6dcc6", outside: "brick", floor: "tiles", roof: "hip", height: 3,
    }),
    kitchen: room("4x5 m", {
      west_of: "shop", door_to: { to: "shop", wide: 1.6, high: 2.3 }, windows: ["west"],
      walls: "tiles", outside: "brick", floor: "tiles", roof: "hip", height: 3, light: 250,
    }),
  },
  things: {
    till: put("till", { in: "shop", at: [-25.5, 0, 1], facing: "east" }),
    shelf: put("shelf", { in: "shop", against: "north" }),
    table: put("table", { in: "shop", corner: "north_east" }),
    stool: put("stool", { next_to: "table" }),
    plant: put("potted_plant", { in: "shop", corner: "north_west" }),
    worktable: put("desk", { in: "kitchen", against: "north" }),
    fridge: put("fridge", { in: "kitchen", corner: "south_west" }),
    bread: put("bread", { on: "worktable" }),
    bench: put("bench", { at: [-18.6, 0, -0.5], facing: "street" }),
    door: put("door", { fills: "shop.door", facing: "street" }),
  },
  start: { at: "far_sidewalk.middle", facing: "shop" },
  goal: ({ world }) => world.state.sold,
})
