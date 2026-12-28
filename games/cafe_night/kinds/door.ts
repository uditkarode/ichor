import { kind } from "ichor"
export default kind({
  model: "oak_door",
  state: { locked: true, open: false },
  hint: ({ self }) => (self.locked ? "Unlock" : self.open ? "Close" : "Open"),
  pose: ({ self }) => ({ turn: self.open ? 95 : 0, seconds: 0.7 }),
  on: {
    use({ self, by }) {
      if (self.locked && !by.has("office_key")) return by.hint("Locked.")
      self.locked = false
      self.open = !self.open
      self.sound("door", { loud: 0.5 })
    },
  },
})
