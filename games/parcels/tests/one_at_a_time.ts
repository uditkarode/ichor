import { test } from "ichor"

export default test({
  place: "street",
  play({ bot, world, player, expect }) {
    bot.click("Start")
    bot.take("parcel_colette")
    bot.take("parcel_yuna")
    expect(player.items.length === 1 && player.has("parcel_yuna"), "the player carries one parcel")
    expect(world.thing("parcel_colette").distance("bench") < 1, "the other one is back on the bench")
    bot.take("parcel_colette")
    expect(player.items.length === 1 && player.has("parcel_colette"), "it can be taken again")
  },
})
