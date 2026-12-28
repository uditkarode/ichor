import { character } from "ichor"

export default character({
  figure: "Male_Adult_10",
  label: "Guard",
  state: { mood: "calm" as "calm" | "curious" | "chasing" },
  sight: { far: 14, wide: 110 },
  on: {
    hear({ self, sound }) {
      if (self.mood === "chasing" || sound.name === "steps" && sound.level < 0.25) return
      if (self.mood === "calm") self.say(sound.name === "whistle" ? "Who's whistling there?" : "What was that?")
      self.mood = "curious"
      self.goTo(sound.at)
    },
    see({ self, who, world }) {
      if (who.name === "mira") return
      if (self.mood !== "chasing") {
        self.say("Hey! Stop!")
        world.state.seen += 1
      }
      self.mood = "chasing"
      if ("is_player" in who) self.follow(who, { run: true, distance: 0.5 })
    },
    lose({ self, last }) {
      if (self.mood !== "chasing") return
      self.mood = "curious"
      self.goTo(last, { run: true })
    },
    done({ self, task }) { if (task === "goTo") { self.lookAround(5); self.after(5, "calm_down") } },
    stuck({ self }) { self.lookAround(3); self.after(3, "calm_down") },
    touch({ self, by, world }) { if (by.is_player && self.mood === "chasing") world.lose("The guard has you.") },
  },
  events: {
    calm_down({ self }) {
      if (self.mood !== "curious" || self.task === "goTo") return
      self.mood = "calm"
      self.say("Must have been the wind.")
      self.patrol()
    },
  },
})
