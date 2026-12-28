import { kind } from "ichor"

export default kind({
  model: "mask",
  label: "mask of Kerma",
  body: "thin",
  hint: () => "Take the mask of Kerma",
  on: {
    use({ self, by, world }) {
      world.state.mask = true
      self.sound("wood", { loud: 0.15 })
      by.hint("The mask of Kerma.")
      self.remove()
    },
  },
})
