import { character } from "ichor"

export default character({
  figure: "Female_Adult_13",
  label: "Mira",
  sight: false,
  state: { along: false, whistled: -60 },
  hint: ({ self }) => (self.along ? "Ask Mira to wait" : "Ask Mira to come along"),
  on: {
    use({ self, by, world }) {
      self.along = !self.along
      if (self.along) {
        self.say(`I'm behind you. Press ${(world.settings.keys["whistle"] ?? "f").toUpperCase()} and I'll whistle for the guard.`)
        self.follow(by, { distance: 2.5 })
      } else {
        self.say("I'll wait here.")
        self.wait(1)
      }
    },
    tick({ self, player, world }) {
      if (!self.along) return
      const inside = world.isIn(player, "bar") || world.isIn(player, "office")
      if (inside && self.task === "follow") self.goTo("street.behind_cars")
      if (!inside && self.task === "none") self.follow(player, { distance: 2.5 })
    },
  },
  events: {
    whistle({ self, player, world }) {
      if (world.time - self.whistled < 20) return player.hint("Mira needs a moment before she whistles again")
      self.whistled = world.time
      self.sound("whistle")
    },
  },
})
