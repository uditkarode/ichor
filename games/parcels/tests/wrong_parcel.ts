import { test } from "ichor"

export default test({
  place: "street",
  play({ bot, world, player, expect }) {
    const colette = world.thing("colette")
    bot.click("Start")
    bot.take("parcel_yuna")
    bot.use("colette")
    expect(colette.wrong === 1 && !colette.got, "Colette does not take Yuna's parcel")
    expect(world.lines.some(l => l.who === "Colette" && l.text.includes("Can't you read")), "she is annoyed")
    expect(player.has("parcel_yuna") && bot.reads("0 of 3 delivered"), "the player keeps it, and it does not count")
    bot.use("colette")
    expect(world.lines.some(l => l.text.includes("the wrong parcel again")), "the second time she says something else")
    bot.use("yuna")
    expect(world.thing("yuna").got, "Yuna still takes it")
  },
})
