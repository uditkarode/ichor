import { kind } from "ichor"
import { draw, shows } from "../shared/street.js"
import { mix } from "../shared/audio.js"

export default kind({
  most: 1,
  body: "thin",
  model: { box: [0.1, 0.1, 0.1] },
  pose: () => ({ shown: false }),
  shows,
  on: {
    start({ self, world }) {
      draw(self, world, true)
    },
    tick({ self, world }) {
      mix(world, self)
      if (world.state.mode !== "pause" || world.time <= world.dt) draw(self, world, world.time <= world.dt)
    },
  },
})
