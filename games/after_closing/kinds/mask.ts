import { kind } from "ichor"

export default kind({
  model: "mask",
  label: "golden mask",
  body: "thin",
  hint: () => "Take the golden mask",
  on: {
    use({ self, by, world }) {
      world.state.mask = true
      self.sound("wood", { loud: 0.15 })
      by.hint("You took the golden mask.")
      self.remove()
    },
  },
})
