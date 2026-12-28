import { kind } from "ichor"

/** Something that rings when it falls. They are only there when Ines has brought them. */
export default kind({
  model: "tin",
  body: "loose",
  carry: true,
  weight: 0.2,
  hint: ({ world }) => (world.state.help === "tins" ? "Take the tin" : null),
  pose: ({ world }) => ({ shown: world.state.help === "tins" }),
  on: { hit({ self, speed }) { if (speed > 1.5) self.sound("metal", { loud: 0.35 }) } },
})
