import { test } from "ichor"

export default test({
  place: "yard",
  play({ bot, world, player, expect }) {
    // The use key puts it on, though nothing in its kind says that it can be carried.
    const hat = world.spawn("hat", { at: [0, 0, 6] }), lamp = world.spawn("lamp", { at: player.at }), ball = world.spawn("ball", { at: player.at })
    bot.wait(0.2)
    bot.take(hat.name as never)
    player.give(ball)
    player.give(lamp)
    bot.wait(0.2)
    expect(player.items.length === 3 && player.has("hat") && player.has("lamp"), `all are among the items: ${player.items.map(i => i.name)}`)
    // The lamp came last, and what flies is the ball, since the lamp is in the other hand.
    bot.throwAt([0, 1, 0])
    bot.wait(0.3)
    expect(!player.has("ball") && player.has("lamp") && player.has("hat"), `what is worn stays on: ${player.items.map(i => i.name)}`)
    // Something to aim with is in the right hand, whatever comes after it.
    const wears = world.spawn("guard", { at: [4, 0, 4], name: "keeper", items: ["blaster", "hat", "lamp"] })
    wears.aimAt(player)
    bot.waitUntil(() => wears.on_target, "someone who wears things aims", 4)
    expect(wears.shoot()?.what?.is_player === true, "and hits")
    player.drop(hat)
    bot.wait(0.2)
    expect(!player.has("hat") && player.has("lamp"), "drop takes it off")
  },
})
