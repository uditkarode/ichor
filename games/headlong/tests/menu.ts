import { graphics, storage, test } from "ichor"
import { display } from "../shared/quality.js"
export default test({
  place: "home",
  play({ bot, world, expect }) {
    const g = world.state
    expect(g.tier === 2 && display().upscaling === "native", "Best defaults to native resolution")
    for (const [label, mode] of [
      ["best", "performance"],
      ["fast", "balanced"],
      ["balanced", "native"],
    ] as const) {
      bot.click("Graphics: " + label)
      expect(graphics.upscaling === mode && display().upscaling === mode, "live and startup settings agree on " + mode)
    }
    bot.press("down")
    bot.press("return")
    expect(g.mode === "how", "keyboard opens How to ride")
    bot.wait(1)
    bot.click("Got it")
    expect(g.mode === "menu", "instructions return to main menu")
    bot.click("Fullscreen: off")
    expect(graphics.full_screen && storage.read("fullscreen") === true, "the main menu enables and saves fullscreen")
    bot.click("Ride")
    bot.wait(1)
    bot.press("escape")
    const distance = g.dist
    bot.wait(1)
    expect(g.mode === "pause" && g.dist === distance, "the pause menu freezes the ride")
    bot.click("Fullscreen: on")
    expect(!graphics.full_screen && storage.read("fullscreen") === false, "the pause menu restores windowed mode")
    bot.click("Keep riding")
    bot.press("s", 1)
    expect(g.dist > distance && g.speed < 8, "brake while riding")
    bot.press("p")
    bot.click("Main menu")
    expect(g.mode === "menu" && g.dist === 0, "return to the menu")
  },
})
