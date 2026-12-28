import { place, put } from "ichor"
import { HOURS } from "../shared/hours.js"

/** Seconds from the touch to the end. */
const OPENS = 3

export default place({
  base: "alley",
  look: HOURS[0]!.look,
  things: {
    crack: put("crack", { at: [0.392, 0.45, -13.985], facing: "south" }),
    photographer: put("photographer", { at: [1.1, 0, -8.8], facing: 340 }),
    olive_jacket: put("olive_jacket", { at: [-0.7, 0, -4.4], facing: 165 }),
    varsity_jacket: put("varsity_jacket", { at: [-1.35, 0, 0.6], facing: "east" }),
    gray_coat: put("gray_coat", { at: [1.05, 0, -1.7], facing: 250 }),
    pink_hat: put("pink_hat", { at: [-1.7, 0, -8.2], facing: 60 }),
    brimmed_hat: put("brimmed_hat", { at: [2.6, 0, -9.6], facing: 235 }),
    blue_sweater: put("blue_sweater", { at: [1.2, 0, 2.6], facing: 340 }),
    green_sweater: put("green_sweater", { at: [-2.1, 0, -5.9], facing: 80 }),
  },
  start: "alley.south",
  goal: ({ world }) => world.state.opened >= 0 && world.time > world.state.opened + OPENS,
  on: {
    press({ key, world }) {
      if (key !== "hour") return
      world.state.hour = (world.state.hour + 1) % HOURS.length
      world.look(HOURS[world.state.hour]!.look)
    },
  },
})
