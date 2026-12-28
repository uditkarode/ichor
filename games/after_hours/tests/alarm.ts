import { test } from "ichor"

export default test({
  place: "museum",
  play({ bot, world, player, expect }) {
    bot.click("New game")
    bot.choose("Turn off the lights in the east wing.")
    bot.waitUntil(() => world.dialogue === null, "Ines is done")
    bot.goTo([1.6, 0, 0.4])
    bot.waitUntil(() => world.state.alarms === 1, "the camera sets off the alarm", 15)
    expect(world.time < world.state.alarm_until, "it rings")
    expect(player.area === "main", "the player is in the main hall")
  },
})
