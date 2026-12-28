import { kind } from "ichor"

export default kind({
  model: "stair_door",
  label: "Stair door",
  state: { open: false },
  hint: ({ self }) => (self.open ? null : "Open the stair door"),
  pose: ({ self }) => ({ turn: self.open ? 100 : 0, seconds: 1 }),
  on: {
    use({ self, by, world }) {
      if (!world.state.power) {
        self.sound("lock", { loud: 0.3 })
        return by.hint("The lock is electric. It has no power.")
      }
      self.open = true
      self.sound("door")
    },
  },
})
