import { kind } from "ichor"

export default kind({
  model: "safe",
  state: { open: false },
  hint: ({ self }) => (self.open ? null : "Type the code"),
  on: {
    use({ self, world }) {
      if (self.open) return
      world.state.typed = ""
      world.state.typing = true
    },
  },
  events: {
    check({ self, world }) {
      if (world.state.typed === "4172") {
        self.open = true
        world.state.typing = false
        self.sound("lock")
      } else self.sound("buzz", { loud: 0.4 })
      world.state.typed = ""
    },
  },
})
