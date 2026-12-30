import { kind } from "ichor"

export default kind({
  model: { box: [0.02, 0.02, 0.7], color: "#caa36a" },
  body: "flying",
  weight: 0.03,
  most: 12,
  state: { met: "", part: "" },
  on: { hit({ self, other, part }) { self.met = other?.name ?? "level"; self.part = part ?? "" } },
})
