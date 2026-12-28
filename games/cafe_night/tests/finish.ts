import { test } from "ichor"

export default test({
  place: "cafe",
  play({ bot, world, expect }) {
    const guard = world.thing("guard")
    bot.click("Begin")
    bot.sneak(true)
    bot.goTo("street.behind_cars")
    bot.waitUntil(() => guard.distance("bar.west") < 2, "the guard comes near the door", 90)
    bot.press("f")
    bot.waitUntil(() => world.isIn(guard, "far_sidewalk"), "Mira's whistle draws the guard across the street", 30)
    bot.sneak(false)
    bot.goTo("bar.entrance")
    bot.take("key")
    bot.use("note")
    bot.use("office_door")
    bot.goTo("office.middle")
    bot.use("office_door")
    bot.use("safe")
    for (const digit of "4172") bot.click(digit)
    expect(world.thing("safe").open, "the code opens the safe")
    bot.wait(1.5)
    bot.take("ledger")
    bot.waitUntil(() => guard.distance("terrace.middle") < 1.5, "the guard goes out to the terrace", 90)
    bot.press("f")
    bot.waitUntil(() => world.isIn(guard, "far_sidewalk"), "a second whistle works too", 30)
    bot.use("office_door")
    bot.goTo("bar.entrance", { run: true })
    bot.goTo("sidewalk.south", { run: true })
    bot.goTo("far_sidewalk.south", { run: true })
    expect(world.stage === "won" && world.state.seen === 0, "nobody saw the player")
    const { took } = world.state
    expect(took > 30 && Math.abs(took - world.time) < 1, "the time that it took is kept")
    bot.wait(5)
    expect(world.state.took === took, "it stands still after the end")
  },
})
