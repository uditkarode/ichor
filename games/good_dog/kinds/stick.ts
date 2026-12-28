import { kind } from "ichor"

export default kind({
  model: "stick",
  label: "the stick",
  body: "loose",
  weight: 0.25,
  carry: "one_hand",
  state: { thrown: false },
  on: {
    taken({ self }) { self.thrown = false },
    hit({ self, world }) {
      if (self.thrown || self.holder) return
      self.thrown = true
      world.thing("dog").after(0.6, "fetch")
    },
  },
})
