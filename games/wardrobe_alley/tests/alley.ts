import { test } from "ichor"
import { HOURS } from "../shared/hours.js"

export default test({
  place: "alley",
  play({ bot, world, player, expect }) {
    const reference = world.thing("original")
    const [x, , z] = reference.at
    const { camera } = world
    expect(world.isIn(player, "court") && reference.shown && player.at[0] < x, "the static original stands to the right")
    expect(player.wears.map(w => w.garment).join(" ") === "fbx_shorts fbx_jersey", "both imported garments are worn separately")
    bot.wait(0.3)
    const far = camera.far
    expect(far > 3 && Math.abs(camera.at[0] - (x + player.at[0]) / 2) < 0.06, "both figures are framed")
    bot.press("v")
    bot.wait(0.5)
    expect(camera.far < 2.5, "move in to inspect the shirt")
    bot.press("v")
    bot.wait(0.5)
    expect(Math.abs(camera.far - far) < 0.01, "return to the full-length view")
    bot.turnWheel(-30)
    bot.wait(0.5)
    expect(camera.far < far - 0.2, "zoom in with the wheel")
    bot.press("r")
    bot.wait(0.5)
    expect(Math.abs(camera.far - far) < 0.01, "reset restores the original distance")
    expect(world.state.hour === 0, "start after the rain")
    for (let i = 1; i <= HOURS.length; i++) {
      bot.press("t")
      expect(world.state.hour === i % HOURS.length, "cycle through every hour and back to the start")
    }
    const start = player.at[2]
    bot.press("w", 0.5)
    expect(reference.at[0] === x && reference.at[2] === z, "the original stays put")
    expect(Math.abs(player.at[2] - start) > 0.1, "the wearer can walk")
  },
})
