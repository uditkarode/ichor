import { kind } from "ichor"

export default kind({
  model: "portrait",
  label: "small portrait",
  body: "thin",
  hint: () => "Take the small portrait",
  on: {
    use({ self, by, world }) {
      world.state.portrait = true
      self.sound("wood", { loud: 0.15 })
      by.hint("You took the small portrait.")
      self.remove()
    },
  },
})
