import { kind } from "ichor"

export default kind({
  model: "oak_door",
  state: { locked: true, open: false, turn: 0 },
  hint: ({ self, player }) => (self.locked && !player.has("office_key") ? "The door is locked" : self.open ? "Close the door" : "Open the door"),
  pose: ({ self }) => ({ turn: self.turn, seconds: 0.7 }),
  on: {
    use({ self, by }) {
      if (self.locked && !by.has("office_key")) {
        self.sound("lock", { loud: 0.3 })
        return by.hint("The door is locked. Look for the key in the bar.")
      }
      self.locked = false
      self.open = !self.open
      // It opens away from whoever stands there.
      self.turn = !self.open ? 0 : Math.abs(self.bearing(by)) < 90 ? -95 : 95
      self.sound("door", { loud: 0.3 })
    },
  },
})
