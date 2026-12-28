import { kind } from "ichor"

export default kind({
  model: "light_crack",
  body: "thin",
  hint: ({ world }) => (world.state.opened < 0 ? "Touch the light" : null),
  on: { use({ world }) { world.state.opened = world.time } },
})
