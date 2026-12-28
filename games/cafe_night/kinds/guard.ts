import { character } from "ichor"

export default character({
  figure: "Male_Adult_10",
  label: "Guard",
  state: { mood: "calm" as "calm" | "curious" | "chasing", alarmed: false },
  run: 3.2, sight: { far: 11, wide: 100 },
  on: {
    hear({ self, sound }) {
      if (self.mood === "chasing" || sound.name === "steps" && sound.level < 0.25) return
      // On his way to the safe only a bottle or a whistle leads him elsewhere.
      if (self.alarmed && sound.name !== "crash" && sound.name !== "whistle") return
      self.alarmed = sound.name === "beep"
      if (sound.name === "beep") {
        self.mood = "curious"
        self.say("Someone is at the safe!")
        return self.send("check_office")
      }
      if (self.mood === "calm") self.say(sound.name === "whistle" ? "Who is whistling?" : "What was that?")
      self.mood = "curious"
      self.goTo(sound.at)
    },
    see({ self, who, world }) {
      if (who.name === "mira") return
      self.alarmed = false
      if (self.mood !== "chasing") {
        self.say("Hey! Stop!")
        world.state.seen += 1
      }
      self.mood = "chasing"
      if (who.is_player) self.follow(who, { run: true, distance: 0.5 })
    },
    lose({ self, last }) {
      if (self.mood !== "chasing") return
      self.mood = "curious"
      self.goTo(last, { run: true })
    },
    done({ self, task, world }) {
      // A door takes 0.7 seconds to swing open.
      if (self.alarmed && !world.isIn(self, "office")) return self.after(task === "use" ? 0.8 : 0, "check_office")
      if (task === "goTo") { self.lookAround(5); self.after(5, "calm_down") }
    },
    stuck({ self }) { self.lookAround(3); self.after(3, "calm_down") },
    touch({ self, by, world }) { if (by.is_player && self.mood !== "calm") world.lose("The guard caught you.") },
  },
  events: {
    // The door may be shut, so he runs up to it and opens it first.
    check_office({ self, world }) {
      const door = world.thing("office_door")
      if (door.open) self.goTo("office.middle", { run: true })
      else if (self.distance("bar.north") < 1) self.use(door)
      else self.goTo("bar.north", { run: true })
    },
    calm_down({ self }) {
      if (self.mood !== "curious" || self.task === "goTo" || self.task === "use") return
      self.mood = "calm"
      self.alarmed = false
      self.say("It was probably just the wind.")
      self.patrol()
    },
  },
})
