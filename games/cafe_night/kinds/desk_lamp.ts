import { kind } from "ichor"

export default kind({
  model: "desk_lamp",
  pose: ({ world }) => ({ lit: world.thing("light_switch").on }),
})
