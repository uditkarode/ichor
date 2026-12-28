import { kind } from "ichor"

export default kind({
  model: "locker_door",
  state: { open: false },
  hint: ({ self }) => (self.open ? null : "Open the locker"),
  pose: ({ self }) => ({ turn: self.open ? 110 : 0, seconds: 0.5 }),
  on: {
    use({ self }) {
      self.open = true
      self.sound("metal", { loud: 0.2 })
    },
  },
})
