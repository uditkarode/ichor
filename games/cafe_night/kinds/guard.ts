import { character, type ThingName } from "ichor"
export default character({
  figure: "Male_Adult_10",
  state: { mood: "calm" as "calm" | "alert", chasing: null as ThingName | null },
  sight: { far: 14, wide: 110 },
  on: {
    hear({ self, sound }) { self.goTo(sound.at) },
    see({ self, who, world }) {
      if (!("is_player" in who)) return
      self.mood = "alert"
      self.follow(who, { run: true, distance: 0.5 })
      world.state.seen += 1
    },
    lose({ self }) { self.lookAround(4); self.after(4, "calm_down") },
    touch({ by, world }) { if (by.is_player) world.lose("Caught.") },
  },
  events: { calm_down({ self }) { self.mood = "calm"; self.patrol() } },
})
