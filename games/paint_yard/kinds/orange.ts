import { kind } from "ichor"
import { drops, MOST_HITS } from "../shared/rules.js"

/** The paint of all others. */
export default kind({
  model: "orange_ball",
  body: "flying",
  weight: 0,
  most: 32,
  on: {
    hit({ self, world, other, at, normal }) {
      const s = world.state
      if (other?.is_player) {
        s.hits += 1
        s.stained = world.time
        if (s.hits >= MOST_HITS) world.lose(`You held out for ${s.wave - 1} of the waves`)
      } else if (other?.kind !== "painter") world.spawn("orange_splat", { at, up: normal, seconds: 30 })
      drops(world, at, normal, "orange_drop", 3)
      self.sound("splash", { loud: 0.4 })
      self.remove()
    },
  },
})
