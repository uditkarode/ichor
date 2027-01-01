import { graphics, place, storage } from "ichor"
import { savedTier } from "../shared/quality.js"
import { press, update } from "../shared/ride.js"
export default place({
  things: {},
  start: { at: [0, 0, 0] },
  land: { size: 40, beyond: "flat", plants: {} },
  look: { outside: "none", sun: { height: 22, heading: 7 }, clouds: 0, fog: 0, exposure: 0 },
  on: {
    start({ world }) {
      const r = world.state,
        best = storage.read("best")
      r.best = typeof best === "number" ? best : 0
      graphics.full_screen = storage.read("fullscreen") === true
      r.tier = savedTier()
      r.seed = Math.floor(world.random(1, 0xffffff))
      world.spawn("bike", { at: [0, 0, 0] })
    },
    press({ world, key }) {
      press(world, key)
    },
    tick: update,
  },
})
