import { character } from "ichor"
import { score } from "../shared/rules.js"

/** Someone of the other team. They go from cover to cover and shoot at the player when they can. */
export default character({
  figure: "Male_Adult_16",
  sight: false,
  hearing: 0,
  most: 10,
  walk: 1.7,
  run: 4,
  state: { hits: 0, out: false, next: 0 },
  on: {
    start({ self, world }) { self.next = world.time + world.random(2, 4) },
    tick({ self, world, player }) {
      if (self.out || self.posture !== "stands") return
      self.aimAt(player)
      const free = world.ray(self, player)?.what?.is_player === true
      if (free && self.on_target && world.time >= self.next && self.distance(player) < 20) {
        self.next = world.time + world.random(1.4, 3)
        self.launch("orange", 24, { spread: 4.5, kick: 0.6 })
        self.sound("pop", { loud: 0.6 })
      }
      if (self.task === "none") self.goTo({ next_to: world.pick(["crates", "low_west", "low_east", "low_middle", "drums", "barrel_a"]), side: world.pick(["north", "west", "east"]) }, { run: world.random() < 0.5 })
    },
    done({ self, world, task }) {
      if (!self.out) { if (task === "goTo") self.wait(world.random(1, 3)); else if (task === "fall") self.stand(); return }
      if (task === "goTo") self.remove()
      else self.goTo("yard.gate", { run: true })
    },
    stuck({ self }) { self.wait(1) },
    hit({ self, other, part }) {
      if (other?.kind !== "blue" || self.out) return
      self.hits += part === "head" ? 2 : 1
      if (self.hits >= 2) self.send("painted")
    },
  },
  events: {
    painted({ self, world }) {
      if (self.out) return
      self.out = true
      world.state.good += 1
      score(world, 100)
      self.aimAt(null)
      self.say("I'm out!", { seconds: 2 })
      if (self.posture === "stands") self.act("hands_up", { seconds: 1.6 })
    },
  },
})
