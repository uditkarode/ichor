import { kind } from "ichor"

export default kind({
  model: "note",
  body: "thin",
  state: { read: false },
  hint: () => "Read the note",
  on: {
    use({ self, by }) {
      self.read = true
      self.sound("paper")
      by.hint("\"Safe is 4172 until Friday. Lock up! — Henri\"")
    },
  },
})
