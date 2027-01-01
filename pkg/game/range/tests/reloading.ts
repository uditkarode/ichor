import { test } from "ichor"

export default test({
  place: "yard",
  play({ bot, world, player, expect }) {
    let said = ""
    try { player.reload() } catch (e) { said = String(e) }
    expect(said.includes("nothing in their hand"), said)
    player.give(world.spawn("blaster", { at: player.at }))
    bot.wait(0.1)
    player.reload()
    expect(player.reloads, "it begins at once")
    bot.wait(2.3)
    expect(player.reloads, "it takes as long as the movement")
    bot.wait(0.4)
    expect(!player.reloads, "and is over then")
    player.reload({ seconds: 1 })
    bot.wait(1.1)
    expect(!player.reloads, "or as long as the rules say")
    player.reload()
    player.shoot()
    expect(!player.reloads, "a shot breaks it off")

    const guard = world.spawn("guard", { at: [4, 0, 4], name: "gunner", items: ["blaster"] })
    guard.aimAt(player)
    bot.waitUntil(() => guard.on_target, "a character aims", 4)
    guard.reload({ seconds: 1 })
    expect(guard.reloads && !guard.on_target, "and does not while it reloads")
    bot.waitUntil(() => guard.on_target, "but goes on after that", 1.6)
    // A saved game has it, too.
    guard.reload({ seconds: 2 })
    bot.wait(0.5)
    const checkpoint = world.snapshot()
    bot.wait(2)
    expect(!guard.reloads, "it is over")
    world.restore(checkpoint)
    bot.wait(0.1)
    expect(world.all("guard").some(g => g.reloads), "and goes on in the loaded game")
  },
})
