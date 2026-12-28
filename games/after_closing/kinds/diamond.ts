import { kind } from "ichor"

export default kind({
  model: "blue_diamond",
  label: "blue diamond",
  body: "thin",
  hint: () => "Take the blue diamond",
  on: {
    use({ self, by, world }) {
      world.state.diamond = true
      self.sound("chime", { loud: 0.2, only_player: true })
      by.hint("You have the diamond. Go back to Ines in the lobby.")
      world.speed(0.3, { seconds: 0.1 })
      world.camera.zoom(1.6, { seconds: 0.4 })
      self.after(0.5, "go_on")
    },
  },
  events: { go_on({ self, world }) { world.speed(1, { seconds: 0.5 }); world.camera.zoom(1, { seconds: 0.8 }); self.remove() } },
  pose: ({ world }) => ({ shown: !world.state.diamond }),
})
