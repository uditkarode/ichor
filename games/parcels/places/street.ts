import { place, put, zone } from "ichor"
import { delivered, ROUND, secondsLeft } from "../shared/round.js"

/** How long the last one talks before the end shows. */
const LAST_WORDS = 4

export default place({
  base: "bistro",
  look: "noon",
  areas: { sunny_corner: zone([13, 24], [17, 28]) },
  things: {
    bench: put("bench", { at: "square.middle", facing: "square.south" }),
    parcel_colette: put("parcel_colette", { on: "bench", shift: -0.5 }),
    parcel_marcel: put("parcel_marcel", { on: "bench" }),
    parcel_yuna: put("parcel_yuna", { on: "bench", shift: 0.5 }),

    colette: put("colette", { at: "west_street.north", facing: "square" }),
    marcel: put("marcel", { at: "north_street.north", facing: "square" }),
    yuna: put("yuna", { at: "sunny_corner", facing: "archway" }),
  },
  start: { at: "square.south", facing: -14 },
  goal: ({ world }) => world.state.stopped !== null && world.time > world.state.stopped + LAST_WORDS,
  on: {
    tick({ world }) {
      if (world.stage !== "play") return
      if (delivered(world) === ROUND.length) world.state.stopped ??= world.time
      else if (secondsLeft(world) === 0) world.lose()
    },
  },
})
