import { place, put, room } from "ichor"

export default place({
  areas: { hall: room("6x5 m", {}) },
  things: {
    box: put("box", { in: "hall", against: "north" }),
  },
  start: "hall.south",
  goal: ({ world }) => world.thing("box").open,
})
