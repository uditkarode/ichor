import { kind } from "ichor"

export default kind({
  model: "safe_door",
  hint: () => null,
  pose: ({ world }) => ({ turn: world.thing("safe").open ? -110 : 0, seconds: 1.2 }),
})
