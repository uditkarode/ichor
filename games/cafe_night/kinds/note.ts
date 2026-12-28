import { kind } from "ichor"

export default kind({
  model: "note",
  body: "thin",
  state: { read: false, open: false },
  hint: () => "Read the note",
  on: {
    use({ self }) {
      self.read = true
      self.sound("paper")
      self.open = true
      self.after(9, "put_away")
    },
  },
  events: { put_away({ self }) { self.open = false } },
})
