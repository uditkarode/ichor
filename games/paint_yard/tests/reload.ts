import { test } from "ichor"

/** An empty marker fills itself at the next shot, and R fills it before that. */
export default test({
  place: "yard",
  play({ bot, world, player, expect }) {
    const s = world.state
    bot.wait(0.3)
    s.begun = true
    s.next_wave = 999
    s.balls = 2
    bot.press("click", 0.6)
    expect(player.reloads && s.shots === 2, `two balls and no more: ${s.shots}`)
    bot.waitUntil(() => !player.reloads, "it is full again", 3)
    bot.press("click", 0.05)
    expect(s.shots === 3 && s.balls === 59, `the next one flies: ${s.balls}`)
    bot.press("r")
    expect(player.reloads && s.balls === 60, "R fills it")
  },
})
