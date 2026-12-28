import { character } from "ichor"
import type { FigureName, Spot } from "ichor"
import { isRoom } from "./rooms.js"

/** Both guards do the same: they walk their round, look after noises and dark rooms, and run after whoever they see. */
export const guard = (figure: FigureName, label: string, round: readonly Spot[]) => character({
  figure, label,
  state: { mood: "calm" as "calm" | "curious" | "chasing" | "phoning", dark: "" },
  walk: 1.2, run: 3, sight: { far: 6.5, wide: 70 },
  on: {
    see({ self, who, world }) {
      if (!who.is_player) return
      if (self.mood !== "chasing") {
        world.state.seen += 1
        self.say("Hey! Stop right there!")
        world.camera.shake(0.6)
      }
      self.mood = "chasing"
      self.dark = ""
      self.follow(who, { run: true, distance: 0.4 })
    },
    lose({ self, last }) {
      if (self.mood !== "chasing") return
      self.mood = "curious"
      self.say("Where did he go?")
      self.goTo(last, { run: true })
    },
    hear({ self, sound }) {
      if (self.mood === "chasing" || self.mood === "phoning" || sound.name === "voice" || (sound.name === "steps" && sound.level < 0.3)) return
      if (self.mood === "calm") self.say("What was that?")
      self.mood = "curious"
      self.goTo(sound.at)
    },
    done({ self, task, world }) {
      if (task === "use") { self.dark = ""; self.mood = "calm"; return self.patrol(round) }
      if (task === "goTo" && self.mood === "curious") {
        const long = world.time < world.state.alarm_until ? 7 : 4
        self.lookAround(long)
        self.after(long, "calm_down")
      }
      if (task === "goTo" && self.mood === "phoning") self.act("phone", { seconds: 75 })
      if (task === "act" && self.mood === "phoning") { self.mood = "calm"; self.say("They hung up. That's strange."); self.patrol(round) }
    },
    stuck({ self }) { if (self.mood !== "phoning") { self.mood = "curious"; self.lookAround(3); self.after(3, "calm_down") } },
    touch({ self, by, world }) { if (by.is_player && self.mood !== "phoning") world.lose(`${self.label} caught you.`) },
  },
  events: {
    begin({ self }) { self.patrol(round, { wait: 3 }) },
    calm_down({ self }) { if (self.mood === "curious" && self.task !== "goTo") { self.mood = "calm"; self.patrol(round) } },
    /** The place tells of a room that they come into. */
    comes_in({ self, world }) {
      const room = self.area
      if (self.mood !== "calm" || !isRoom(room)) return
      const light = world.thing(`switch_${room}`)
      if (light.on || light.dead) return
      self.dark = room
      self.mood = "curious"
      self.say("Who turned off the lights?")
      self.use(light)
    },
    phone_call({ self }) { self.mood = "phoning"; self.goTo("office.middle") },
    alarm({ self }) {
      if (self.mood === "chasing") return
      self.mood = "curious"
      self.say("Someone is in here!")
      self.goTo(label === "Bruno" ? "main.west" : "main.east", { run: true })
    },
  },
})
