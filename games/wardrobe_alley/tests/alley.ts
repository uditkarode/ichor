import { test } from "ichor"
import { HOURS } from "../shared/hours.js"

export default test({
  place: "alley",
  play({ bot, world, player, expect }) {
    const outfit = () => player.wears.map(w => w.garment).join(" ")
    const { camera } = world
    expect(world.isIn(player, "court") && world.near(player, 20).length === 0, "the visitor starts alone in the court")
    expect(outfit() === "leggings tee overcoat", "the coat goes over the base layers")
    bot.wait(0.3)
    const far = camera.far
    expect(far > 3 && Math.abs(camera.at[0] - player.at[0]) < 0.01, "the full-length view centers the visitor")
    bot.press("v")
    bot.wait(0.5)
    expect(camera.far < 2.5, "move in to inspect the coat")
    bot.press("v")
    bot.wait(0.5)
    expect(Math.abs(camera.far - far) < 0.01, "return to the solo full-length view")
    bot.turnWheel(-30)
    bot.wait(0.5)
    expect(camera.far < far - 0.2, "zoom in with the wheel")
    bot.press("r")
    bot.wait(0.5)
    expect(Math.abs(camera.far - far) < 0.01, "reset restores the original distance")
    bot.press("k")
    expect(outfit() === "leggings tee", "only the coat comes off")
    bot.press("k")
    expect(outfit() === "leggings tee overcoat", "the coat goes back on top")
    expect(world.state.hour === 0, "start after the rain")
    for (let i = 1; i <= HOURS.length; i++) {
      bot.press("t")
      expect(world.state.hour === i % HOURS.length, "cycle through every hour and back to the start")
    }
    const z = player.at[2]
    bot.press("w", 0.5)
    expect(Math.abs(player.at[2] - z) > 0.1, "the visitor can walk in the coat")
  },
})
