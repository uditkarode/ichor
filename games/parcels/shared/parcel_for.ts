import { kind } from "ichor"
import type { ModelName } from "ichor"

/** A parcel that is carried in both hands, one at a time: the one before it goes back to where it came from. */
export const parcelFor = (name: string, model: ModelName, shift: number) => kind({
  model,
  label: `Parcel for ${name}`,
  carry: "two_hands",
  hint: ({ self }) => (self.holder ? null : `Take the parcel for ${name}`),
  on: {
    taken({ self, by }) {
      if (!by.is_player) return
      self.sound("paper", { loud: 0.5 })
      for (const other of by.items) if (other.name !== self.name) other.send("go_back")
    },
  },
  events: {
    go_back({ self }) { self.put({ on: "bench", shift }) },
  },
})
