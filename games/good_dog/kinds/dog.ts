import { character } from "ichor"

export default character({
  figure: "dog",
  label: "Rex",
  notices: ["stranger"],
  sight: { far: 9, wide: 200 },
  state: { doing: "heel" },
  hint: ({ self }) => (self.doing === "heel" ? "Tell Rex to sit" : self.doing === "sit" ? "Call Rex" : null),
  on: {
    start({ self }) { self.send("heel") },
    use({ self }) {
      if (self.doing === "heel") {
        self.doing = "sit"
        self.sit()
      } else if (self.doing === "sit") self.send("heel")
    },
    see({ self, who }) {
      if (who.kind !== "stranger" || self.doing === "fetch") return
      self.doing = "guard"
      self.act("bark", { at: who })
    },
    done({ self, task, world, player }) {
      if (self.doing === "fetch" && task === "pickUp") return self.handOver("stick", player)
      if (self.doing === "fetch" && task === "handOver") {
        world.state.brought += 1
        self.doing = "glad"
        return self.act("wag")
      }
      if (self.doing === "glad") return self.send("heel")
      if (self.doing === "guard") {
        const stranger = world.thing("stranger")
        if (self.distance(stranger) < 9) self.act("bark", { at: stranger })
        else self.send("heel")
      }
    },
    stuck({ self }) { self.after(1, "heel") },
  },
  events: {
    heel({ self, player, world }) {
      self.doing = "heel"
      const stick = world.thing("stick")
      if (stick.thrown && !stick.holder) return self.send("fetch")
      self.follow(player, { distance: 1.4 })
    },
    /** The stick came down. A dog that barks fetches it later. */
    fetch({ self }) {
      if (self.doing !== "heel" && self.doing !== "sit") return
      self.doing = "fetch"
      self.pickUp("stick")
    },
  },
})
