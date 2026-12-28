import { character } from "ichor"
import type { FigureName, Spot } from "ichor"
import { isRoom } from "./rooms.js"

/** Both guards do the same: they walk their round, look after noises and dark rooms, and run after whoever they see. */
export const guard = (figure: FigureName, label: string, round: readonly Spot[]) => character({
  figure, label,
  state: { mood: "calm" as "calm" | "curious" | "chasing" | "phoning", dark: "" },
  walk: 1.25, run: 3.3, sight: { far: 7.5, wide: 85 },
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
    done({ self, task }) {
      if (task === "use") { self.dark = ""; self.mood = "calm"; return self.patrol(round) }
      if (task === "goTo" && self.mood === "curious") { self.lookAround(4); self.after(4, "calm_down") }
      if (task === "goTo" && self.mood === "phoning") self.act("phone", { seconds: 75 })
      if (task === "act" && self.mood === "phoning") { self.mood = "calm"; self.say("That was just a wrong number."); self.patrol(round) }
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
      self.say("Who turned off the light?")
      self.use(light)
    },
    phone_call({ self }) { self.mood = "phoning"; self.goTo("office.middle") },
  },
})
