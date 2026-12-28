import { test } from "ichor"

export default test({
  place: "cafe",
  play({ bot, world, player, expect }) {
    const guard = world.thing("guard")
    const safe = world.thing("safe")
    const wrong = (): void => { for (const digit of "1234") bot.click(digit) }
    bot.click("Begin")
    player.give("key")
    player.put({ at: "office.middle" })
    bot.use("office_door")
    bot.use("office_door")
    guard.put({ at: "far_sidewalk.north" })
    guard.wait(60)
    bot.use("safe")
    wrong()
    wrong()
    bot.click("Leave")
    bot.wait(2)
    expect(safe.tries === 1 && safe.beeps === 0 && !guard.alarmed, "after two wrong codes it is still quiet")
    bot.use("safe")
    wrong()
    expect(safe.beeps > 0 && !world.state.typing, "the third wrong code makes the safe beep")
    bot.waitUntil(() => guard.alarmed, "the guard hears it from across the street, through the shut door", 1)
    bot.waitUntil(() => guard.speed > 3, "he runs", 2)
    bot.waitUntil(() => world.isIn(guard, "office"), "he opens the door and comes in", 20)
    bot.waitUntil(() => world.stage === "lost", "he catches a player who stays in the light", 10)
  },
})
