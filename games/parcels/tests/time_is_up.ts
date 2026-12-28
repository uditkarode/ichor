import { test } from "ichor"

export default test({
  place: "street",
  play({ bot, world, expect }) {
    bot.wait(5)
    bot.click("Start")
    expect(bot.reads("3:00"), "the clock waits for the start")
    bot.take("parcel_colette")
    bot.use("colette")
    bot.wait(170 - world.time)
    expect(world.stage === "play" && bot.reads("0:10"), "ten seconds are left")
    bot.waitUntil(() => world.stage === "lost", "three minutes end the game", 11)
    expect(bot.reads("Time's up") && bot.reads("Parcels delivered: 1 of 3"), "the end screen counts what was delivered")
    bot.click("Play again")
    expect(world.stage === "play" && !world.thing("colette").got && bot.reads("before the time runs out"), "it begins anew")
    bot.click("Start")
    expect(bot.reads("3:00") && bot.reads("0 of 3 delivered"), "with a full clock")
  },
})
