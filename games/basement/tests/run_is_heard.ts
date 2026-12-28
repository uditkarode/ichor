import { test } from "ichor"

export default test({
  place: "basement",
  within: 120,
  play({ bot, world, expect }) {
    const walker = world.thing("walker")
    bot.goTo("hall.south")
    bot.goTo("cell")
    expect(walker.heard === 0 && !walker.hunting, "walking is not heard from another room")
    bot.goTo("hall.south", { run: true })
    expect(walker.heard > 0 && walker.hunting, "running is heard from another room")
    bot.waitUntil(() => world.stage === "lost", "it comes and catches a player who stays there", 30)
    bot.click("Try again")
    expect(world.stage === "play" && world.time < 1, "the basement begins anew")
    expect(world.place === "basement", "the start screen stays away")
    expect(world.state.placed === 0 && !world.state.power, "the power is out again")
  },
})
