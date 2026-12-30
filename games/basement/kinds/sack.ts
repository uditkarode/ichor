import { kind } from "ichor"

/** The sack over the head of whoever walks around down there. */
export default kind({ model: "sack", body: "thin", worn: { on: "head", shift: [0, -0.26, 0] }, hold: { grip: "flat", thumb: "top", palm: "back" } })
