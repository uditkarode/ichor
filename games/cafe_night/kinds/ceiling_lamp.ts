import { kind } from "ichor"

export default kind({
  model: "ceiling_lamp",
  body: "thin",
  pose: ({ world }) => ({ lit: world.thing("light_switch").on }),
})
