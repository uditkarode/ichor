import { test } from "ichor"

export default test({
  place: "street",
  play({ bot, world, player, expect }) {
    expect(bot.reads("Parcels"), "the start screen shows first")
    bot.click("Start")
    expect(bot.reads("3:00") && bot.reads("No parcel"), "the clock begins at three minutes, with empty hands")

    bot.take("parcel_marcel")
    expect(bot.reads("Marcel"), "the display tells whose parcel it is")
    bot.goTo("marcel", { near: 3 })
    expect(world.lines.some(l => l.text.includes("I'm Marcel")), "Marcel tells his name")
    bot.use("marcel")
    expect(world.thing("marcel").got && !player.has("parcel_marcel"), "Marcel has his parcel")
    expect(world.lines.some(l => l.text.includes("my records")), "he says something about it")
    expect(bot.reads("1 of 3 delivered"), "the display counts it")

    bot.take("parcel_yuna")
    bot.use("yuna")
    expect(world.thing("yuna").got, "Yuna has her parcel")
    bot.take("parcel_colette")
    bot.use("colette")
    expect(world.thing("colette").got && world.stage === "play", "Colette can say thanks before the end")
    bot.waitUntil(() => world.stage === "won", "the third delivery ends the game", 6)
    expect(bot.reads("You delivered them all") && bot.reads("Parcels delivered: 3 of 3"), "the end screen counts them")
  },
})
