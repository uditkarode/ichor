import { kind } from "ichor"

export default kind({
  model: "oak_door",
  state: { locked: true, open: false },
  hint: ({ self, player }) => (self.locked && !player.has("office_key") ? "Locked" : self.open ? "Close the door" : "Open the door"),
  pose: ({ self }) => ({ turn: self.open ? 95 : 0, seconds: 0.7 }),
  on: {
    use({ self, by }) {
      if (self.locked && !by.has("office_key")) {
        self.sound("lock", { loud: 0.3 })
        return by.hint("Locked. The key must be somewhere in the bar.")
      }
      self.locked = false
      self.open = !self.open
      self.sound("door", { loud: 0.3 })
    },
  },
})
