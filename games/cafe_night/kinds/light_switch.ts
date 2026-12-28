import { kind } from "ichor"

export default kind({
  model: "light_switch",
  body: "thin",
  state: { on: true },
  hint: ({ self }) => (self.on ? "Switch the light off" : "Switch the light on"),
  on: {
    use({ self }) {
      self.on = !self.on
      self.sound("switch", { loud: 0.3 })
      self.send("dim")
    },
  },
  events: {
    // The camera gets used to the dark, so it has to be told to leave a dark office dark.
    dim({ self, player, world }) { world.look(!self.on && world.isIn(player, "office") ? { from: "night", exposure: -2 } : "night") },
  },
})
