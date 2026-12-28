import { kind } from "ichor"

export default kind({
  model: "fuse_box",
  label: "Fuse box",
  hint: ({ world }) =>
    world.state.power || world.state.placed === 3 ? null : world.state.carried ? "Put the fuses in" : "Look into the fuse box",
  on: {
    use({ self, by, world }) {
      const { state } = world
      if (!state.carried) return by.hint(state.placed ? `${3 - state.placed} fuses are still missing.` : "Three fuses are missing.")
      state.placed += state.carried
      state.carried = 0
      self.sound("click")
      if (state.placed < 3) return by.hint(`${state.placed} of 3 fuses are in.`)
      self.after(0.8, "power_on")
    },
  },
  events: {
    power_on({ self, world, player }) {
      world.state.power = true
      world.look({ exposure: -0.9 })
      self.sound("switch")
      self.sound("bang", { loud: 0.4 })
      player.hint("The power is back. It heard that. Get to the stair door!")
      world.thing("walker").send("come_to_box")
    },
  },
})
