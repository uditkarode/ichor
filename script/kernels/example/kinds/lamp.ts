import { kind } from "ichor"
import type { Vec3 } from "ichor"
import { moths } from "kernels"

const up = ([x, y, z]: Vec3, by: number): Vec3 => [x, y + by, z]

export default kind({
  model: "street_lamp",
  shows: ["moth"],
  state: { swarm: moths.Swarm, stirred: 0 },
  on: {
    start({ self }) { self.swarm = moths.new({ count: 20000, around: up(self.at, 2.2) }) },
    tick({ self, world, player }) {
      const out = moths.step(self.swarm, { dt: world.dt, bulb: up(self.at, 2.2), scare: up(player.at, 1.6) })
      self.stirred = out.stirred
      self.show(out.copies, { model: "moth" })
    },
  },
})
