import { place, put, room } from "ichor"

export default place({
  look: { from: "night", exposure: -2.2 },
  areas: { cell: room("4x4 m", { walls: "plaster", floor: "concrete", ceiling: "concrete", height: 2.5, light: 0 }) },
  things: {
    mattress: put("mattress", { in: "cell", corner: "south_west" }),
    crate: put("crate_low", { in: "cell", against: "west", shift: 0.8 }),
    lantern: put("lantern", { on: "crate" }),
  },
  start: { at: "cell.east", facing: "lantern" },
})
