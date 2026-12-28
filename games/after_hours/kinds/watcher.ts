import { kind } from "ichor"

/** The camera in the main hall. It turns from side to side together with its light. */
export default kind({
  model: "security_camera_01",
  label: "camera",
  body: "thin",
  hint: () => null,
  pose: ({ world }) => ({ turn: world.thing("camera_light").turned }),
})
