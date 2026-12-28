import { kind } from "ichor"
import { drops } from "../shared/rules.js"

/** The player's paint. */
export default kind({
  model: "blue_ball",
  body: "flying",
  weight: 0,
  most: 24,
  on: {
    hit({ self, world, other, at, normal }) {
      if (other?.kind === "drone") other.send("burst")
      else if (other?.kind !== "painter") world.spawn("blue_splat", { at, up: normal, seconds: 40 })
      drops(world, at, normal, "blue_drop", 4)
      self.sound("splash", { loud: 0.4 })
      self.remove()
    },
  },
})
