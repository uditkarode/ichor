import { test } from "ichor"
export default test({
  place: "home",
  play({ world, bot, expect }) {
    const g = world.state
    bot.press("return", 2.7)
    expect(g.dist > 26 && g.dist < 28 && g.lock === -1, "the first 3.5 seconds are free")
    bot.wait(1.5)
    const marked = g.other
    expect(g.lock !== -1 && marked !== -1 && g.nerve === 34, "the first pair is in sight")
    bot.press("space")
    expect(g.lock === marked && g.nerve === 19, "a tap spends 15 to switch")
    bot.press("p")
    bot.click("Start over")
    bot.waitUntil(() => g.mode === "over", "a head-on collision ends the ride", 14)
    const finalScore = g.score
    bot.wait(1.1)
    expect(g.score === finalScore, "the animated tally leaves the final score unchanged")
    expect(g.best >= Math.round(g.score) && g.by === "sedan", "record the best score and the car")
    const best = g.best
    bot.press("r")
    expect(g.mode === "ride" && g.dist < 3 && g.best === best, "retry resets the ride and keeps the score")
  },
})
