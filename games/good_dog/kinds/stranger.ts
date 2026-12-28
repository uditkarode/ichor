import { character } from "ichor"

export default character({
  figure: "Male_Adult_10_hood",
  label: "A stranger",
  sight: false,
  state: { scared: false },
  on: {
    start({ self }) { self.after(25, "come") },
    hear({ self, sound }) {
      if (sound.name !== "bark" || !sound.by || self.scared || self.distance(sound.by) > 10) return
      self.scared = true
      self.say("Okay, okay! I'm leaving.")
      self.goTo("street", { run: true })
    },
    done({ self, task }) { if (task === "goTo" && !self.scared) self.lookAround(6) },
  },
  events: { come({ self }) { self.goTo("gate") } },
})
