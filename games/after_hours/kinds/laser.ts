import { kind } from "ichor"
import { alarm } from "../shared/alarm.js"

const ON = 2.4, OFF = 1.8

/** A row of beams that goes on and off. Whoever is in it while it is on sets off the alarm. */
export default kind({
  model: "laser_row",
  body: "thin",
  hint: () => null,
  state: { on: true, late: 0 },
  pose: ({ self }) => ({ shown: self.on }),
  on: {
    tick({ self, world, player }) {
      self.on = (world.time + self.late) % (ON + OFF) < ON && world.time > world.state.alarm_until
      if (self.on && player.area === "vault" && Math.abs(player.at[2] - self.at[2]) < 0.26) alarm(world)
    },
  },
})
