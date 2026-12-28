import { kind } from "ichor"

export default kind({
  model: "oak_door",
  state: { open: false, turn: 0 },
  hint: ({ self }) => (self.open ? "Close the door" : "Open the door"),
  pose: ({ self }) => ({ turn: self.turn, seconds: 0.7 }),
  on: {
    use({ self, by }) {
      self.open = !self.open
      // It opens away from whoever stands there.
      self.turn = !self.open ? 0 : Math.abs(self.bearing(by)) < 90 ? -95 : 95
      self.sound("door", { loud: 0.3 })
    },
  },
})
