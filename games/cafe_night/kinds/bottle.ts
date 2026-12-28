import { kind } from "ichor"

export default kind({
  model: "bottle",
  body: "loose",
  weight: 0.9,
  carry: true,
  state: { thrown: false },
  on: {
    taken({ self, by }) { self.thrown = true; by.hint("Q throws the bottle") },
    hit({ self, speed }) {
      if (!self.thrown || speed < 3) return
      self.sound("crash")
      self.remove()
    },
  },
})
