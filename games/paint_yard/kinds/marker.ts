import { kind } from "ichor"

export default kind({ model: "marker", label: "paintball gun", body: "thin", carry: true, most: 14, aim: { as: "rifle", muzzle: [0, 0.165, -0.28], grip: [0, 0.085, 0.135], rest: [0, 0.075, -0.02] } })
