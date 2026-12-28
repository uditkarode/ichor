import { character } from "ichor"
import type { FigureName, KindName } from "ichor"

/** Someone who waits for a parcel. They tell their name when the player comes near, and take only the parcel with that name on it. */
export const waiting = (name: string, figure: FigureName, parcel: KindName, says: { hello: string; thanks: string; wrong: readonly string[] }) => character({
  figure,
  label: name,
  sight: false,
  hearing: 0,
  state: { met: false, got: false, wrong: 0 },
  hint: ({ self, player }) => (self.got ? null : player.items.length > 0 ? `Give the parcel to ${name}` : `Talk to ${name}`),
  on: {
    tick({ self, player }) {
      if (self.met || self.distance(player) > 6) return
      self.met = true
      self.act("wave", { at: player })
      self.say(says.hello, { seconds: 5 })
    },
    use({ self, by }) {
      const parcelInHand = by.items.at(-1)
      if (!parcelInHand) {
        self.lookAt(by)
        self.say(says.hello, { seconds: 5 })
      } else if (parcelInHand.kind === parcel) {
        self.got = true
        self.give(parcelInHand)
        self.lookAt(by)
        self.say(says.thanks, { seconds: 5 })
        self.sound("chime", { loud: 0.5 })
      } else {
        self.act(self.wrong % 2 === 0 ? "shake_head" : "shrug", { at: by })
        self.say(says.wrong[self.wrong % says.wrong.length]!, { seconds: 5 })
        self.wrong += 1
      }
    },
  },
})
