import { kind } from "ichor"

export default kind({
  model: "keycard",
  body: "thin",
  hint: () => "Take the keycard",
  on: {
    use({ self, by }) {
      by.give(self)
      self.sound("click", { loud: 0.5 })
      by.hint("You have the keycard. Go to the vault, north of the main hall.")
    },
  },
})
