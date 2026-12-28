import { kind } from "ichor"

export default kind({
  model: "wind_wheel",
  state: { wind: 0.8 },
  pose: ({ self }) => ({ play: self.wind }),
  on: { start({ self }) { self.after(6, "gust") } },
  events: {
    gust({ self, world }) {
      self.wind = world.random(0.4, 1.6)
      self.after(world.random(4, 9), "gust")
    },
  },
})
