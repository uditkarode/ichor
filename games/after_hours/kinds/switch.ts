import { kind } from "ichor"

export default kind({
  model: "light_switch",
  label: "light switch",
  body: "thin",
  // Without current it is `dead`.
  state: { on: true, dead: false },
  hint: ({ self }) => (self.dead ? null : self.on ? "Turn the lights off" : "Turn the lights on"),
  on: {
    use({ self }) {
      if (self.dead) return
      self.on = !self.on
      self.sound("switch", { loud: 0.4 })
    },
  },
})
