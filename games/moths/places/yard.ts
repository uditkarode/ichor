import { place, put } from "ichor"

export default place({
  look: "night",
  things: { lamp: put("lamp", { at: [0, 0, 0] }) },
  start: { at: [0, 0, 12], facing: "north" },
  goal: ({ world }) => world.thing("lamp").stirred > 0.2,
})
