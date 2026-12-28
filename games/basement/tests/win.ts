import { test } from "ichor"

export default test({
  place: "basement",
  within: 400,
  play({ bot, world, player, expect }) {
    const walker = world.thing("walker")
    const waitForItIn = (area: string) => bot.waitUntil(() => walker.area === area, `it walks into ${area}`, 90)

    bot.take("lantern")
    waitForItIn("boiler_room")
    bot.use("locker_door")
    bot.wait(0.6)
    bot.use("fuse_laundry")
    expect(world.state.carried === 1, "the locker has a fuse")
    bot.use("stair_door")
    expect(!world.thing("stair_door").open, "the stair door stays shut without power")
    bot.goTo("cell")
    bot.use("fuse_box")
    expect(world.state.placed === 1 && !world.state.power, "one fuse is not enough")
    bot.goTo("cell")
    waitForItIn("laundry")
    bot.use("fuse_boiler")
    bot.use("fuse_storage")
    expect(world.state.carried === 2, "the player carries the other two")
    expect(player.has("lantern"), "the player still has the lantern")
    waitForItIn("laundry")
    bot.use("fuse_box")
    bot.waitUntil(() => world.state.power, "three fuses bring the power back", 3)
    bot.goTo("boiler_room")
    bot.goTo("storage")
    bot.use("stair_door")
    bot.wait(1)
    bot.goTo("stairs")
    expect(world.stage === "won", "the stairs end the game")
  },
})
