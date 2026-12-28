import { kind } from "ichor"

const TRIES = 3

export default kind({
  model: "safe",
  state: { open: false, tries: TRIES, beeps: 0 },
  hint: ({ self }) => (self.open ? null : "Type the code"),
  on: {
    use({ self, world }) {
      if (self.open) return
      world.state.typed = ""
      world.state.typing = true
    },
  },
  events: {
    check({ self, world, player }) {
      if (world.state.typed === "4172") {
        self.open = true
        self.tries = TRIES
        self.beeps = 0
        world.state.typing = false
        self.sound("lock")
      } else {
        self.tries -= 1
        if (self.tries > 0) self.sound("buzz", { loud: 0.4 })
        else {
          self.tries = TRIES
          self.beeps = 14
          world.state.typing = false
          player.hint("Third wrong code. The whole street can hear that!")
          self.send("beep")
        }
      }
      world.state.typed = ""
    },
    beep({ self }) {
      if (self.beeps === 0) return
      self.beeps -= 1
      self.sound("beep", { loud: 20 })
      self.after(0.5, "beep")
    },
  },
})
