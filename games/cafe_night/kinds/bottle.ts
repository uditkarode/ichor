import { kind } from "ichor"

export default kind({
  model: "bottle",
  body: "loose",
  weight: 0.9,
  carry: true,
  state: { thrown: false },
  on: {
    taken({ self, by }) { self.thrown = true; by.hint("Press Q to throw the bottle and distract the guard") },
    hit({ self, speed }) {
      if (!self.thrown || speed < 3) return
      self.sound("crash")
      self.remove()
    },
  },
})
