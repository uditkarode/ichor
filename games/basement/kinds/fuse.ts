import { kind } from "ichor"

export default kind({
  model: "fuse",
  body: "thin",
  hint: () => "Take the fuse",
  on: {
    use({ self, by, world }) {
      world.state.carried += 1
      const left = 3 - world.state.placed - world.state.carried
      by.hint(left ? "You found a fuse." : "That was the last fuse. Take it to the fuse box.")
      self.sound("glass", { loud: 0.2 })
      self.remove()
    },
  },
})
