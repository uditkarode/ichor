import { kind } from "ichor"
import { alarm } from "../shared/alarm.js"

const WIDE = 42, DOWN = 34, BEAM = 12.5
const RAD = Math.PI / 180

/** What the camera is looking at is lit. Whoever stays in that light sets off the alarm. */
export default kind({
  model: "camera_light",
  forms: ["camera_light_red"],
  body: "thin",
  hint: () => null,
  // `noticed` goes from 0 to 1 while the player is in the light.
  state: { turned: 0, clock: 0, noticed: 0 },
  pose: ({ self, world }) => ({ turn: self.turned, model: self.noticed > 0.01 || world.time < world.state.alarm_until ? "camera_light_red" : "camera_light" }),
  on: {
    tick({ self, world, player }) {
      const s = world.state
      if (world.time < s.alarm_until || !s.begun) { self.noticed = 0; return }
      const [x, y, z] = self.at
      const to = [player.at[0] - x, player.at[1] + 0.9 - y, player.at[2] - z] as const
      const far = Math.hypot(...to)
      // `heading` has the turn of the pose in it.
      const turn = self.heading * RAD, down = DOWN * RAD
      const along = [Math.sin(turn) * Math.cos(down), -Math.sin(down), -Math.cos(turn) * Math.cos(down)] as const
      const angle = Math.acos(Math.min(1, (to[0] * along[0] + to[1] * along[1] + to[2] * along[2]) / far)) / RAD
      const inside = player.area === "main" && angle < BEAM && world.ray(self, player)?.what?.is_player === true
      if (inside) {
        if (self.noticed === 0) world.sound("beep", self.at, { loud: 0.2, only_player: true })
        self.noticed = Math.min(1, self.noticed + world.dt / 0.7)
        if (self.noticed === 1) alarm(world)
      } else {
        self.noticed = Math.max(0, self.noticed - world.dt)
        self.clock += world.dt
        self.turned = Math.sin(self.clock * 0.55) * WIDE
      }
    },
  },
})
