import { kind } from "ichor"

export default kind({
  model: "fuse",
  body: "thin",
  state: { place: 1 },
  pose: ({ self, world }) => ({ shown: world.state.placed >= self.place }),
})
