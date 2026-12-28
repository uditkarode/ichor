import { kind } from "ichor"

export default kind({
  model: "fuse_box",
  label: "Fuse box",
  hint: ({ world }) =>
    world.state.power || world.state.placed === 3 ? null : world.state.carried ? "Put in the fuses" : "Check the fuse box",
  on: {
    use({ self, by, world }) {
      const { state } = world
      if (!state.carried) return by.hint(state.placed ? "Some fuses are still missing." : "The fuses are missing. You have to find them.")
      state.placed += state.carried
      state.carried = 0
      self.sound("click")
      if (state.placed < 3) return by.hint("Some fuses are still missing.")
      self.after(0.8, "power_on")
    },
  },
  events: {
    power_on({ self, world, player }) {
      world.state.power = true
      world.look({ exposure: -0.9 })
      self.sound("switch")
      self.sound("bang", { loud: 0.4 })
      player.hint("The power is back! It heard the noise. Run to the stair door!")
      world.thing("walker").send("come_to_box")
    },
  },
})
