import { kind } from "ichor"
import { score } from "../shared/rules.js"

/** Flies around the player and lets paint go at them. */
export default kind({
  model: "drone",
  body: "still",
  most: 8,
  state: { turn: 0, way: 1, high: 3, next: 0 },
  on: {
    start({ self, world }) {
      self.turn = world.random(0, 6.28)
      self.way = world.pick([-1, 1])
      self.high = world.random(2.4, 3.8)
      self.next = world.time + world.random(3, 5)
    },
    tick({ self, world, player }) {
      const t = world.time
      self.turn += self.way * 0.22 * world.dt
      const far = 8 + Math.sin(t * 0.4 + self.high * 9) * 2.5
      const goal = [player.at[0] + Math.sin(self.turn) * far, self.high + Math.sin(t * 1.7 + self.high) * 0.25, player.at[2] - Math.cos(self.turn) * far] as const
      // It keeps inside the walls and comes nearer to where it should be by some meters a second.
      const inside = [Math.max(-11, Math.min(11, goal[0])), goal[1], Math.max(-14, Math.min(11, goal[2]))] as const
      const off = inside.map((v, i) => v - self.at[i]!)
      const step = Math.min(1, (3.2 * world.dt) / Math.max(Math.hypot(...off), 0.001))
      self.put({ at: [self.at[0] + off[0]! * step, self.at[1] + off[1]! * step, self.at[2] + off[2]! * step], facing: (Math.atan2(player.at[0] - self.at[0], self.at[2] - player.at[2]) * 180) / Math.PI }, { moves: true })
      if (t < self.next || world.stage !== "play") return
      self.next = t + world.random(3, 5)
      const from = [self.at[0], self.at[1] - 0.08, self.at[2]] as const
      if (world.ray(from, player, { past: self })?.what?.is_player !== true) return
      const way = [player.at[0] - from[0], player.at[1] + 1.2 - from[1], player.at[2] - from[2]] as const
      const speed = 15 / Math.hypot(...way)
      const miss = (): number => world.random(-1.1, 1.1)
      world.spawn("orange", { at: from, speed: [way[0] * speed + miss(), way[1] * speed + miss() * 0.5, way[2] * speed + miss()] })
      self.sound("pop", { loud: 0.5 })
    },
  },
  events: {
    burst({ self, world }) {
      if (self.removed) return
      score(world, 50)
      world.state.good += 1
      for (let i = 0; i < 8; i++) world.spawn("shard", { at: self.at, speed: [world.random(-3, 3), world.random(0, 4), world.random(-3, 3)], seconds: world.random(3, 6) })
      self.effect("sparks", { size: 1.4 })
      self.effect("smoke", { size: 0.5 })
      self.sound("crash", { loud: 0.4 })
      self.remove()
    },
  },
})
