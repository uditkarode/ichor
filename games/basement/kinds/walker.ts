import { character } from "ichor"

export default character({
  figure: "Business_Male_04",
  label: "Something",
  walk: 1.1,
  run: 3,
  sight: false,
  hearing: 1.5,
  state: { hunting: false, heard: 0, has_you: false },
  on: {
    start({ self }) {
      self.patrol()
      self.send("heartbeat")
    },
    hear({ self, sound, player }) {
      if (sound.by !== player || sound.name !== "steps" || self.has_you) return
      // Steps of someone who walks reach a level of 0.35 at arm's length, and 0.3 at about two meters.
      if (!player.runs && sound.level < 0.3) return
      if (player.runs) {
        self.heard += 1
        if (!self.hunting) player.hint("It heard you.")
      }
      self.hunting = true
      self.goTo(sound.at, { run: player.runs })
    },
    touch({ self, world, by }) {
      if (!by.is_player || self.has_you || world.stage !== "play") return
      self.has_you = true
      self.lookAt(by)
      // In a doorway there is no place to put the player, and then they keep looking where they did.
      try { by.put({ at: by.at, facing: by.heading + by.bearing(self) }, { moves: true }) } catch {}
      self.sound("shout")
      self.after(1.1, "catch")
    },
    done({ self, task, player }) {
      if (self.has_you) return
      if (task === "goTo") {
        // Up close it hears breath, so whoever made the noise has to leave the spot.
        if (self.hunting && self.distance(player) < 3 && self.area === player.area) return self.goTo(player.at)
        return self.lookAround(4)
      }
      if (task === "lookAround") self.send("give_up")
    },
    stuck({ self }) { self.send("give_up") },
  },
  events: {
    catch({ world }) { world.lose() },
    give_up({ self }) {
      if (self.has_you) return
      self.hunting = false
      self.patrol()
    },
    come_to_box({ self }) {
      self.hunting = true
      self.goTo("fuse_box")
    },
    /** The player's heart, faster and louder the nearer it is. */
    heartbeat({ self, player }) {
      const near = Math.max(0, 1 - self.distance(player) / 8)
      if (near > 0) player.sound("heartbeat", { loud: 0.1 + near * 0.5 })
      self.after(1.4 - near * 0.8, "heartbeat")
    },
  },
})
