import { test } from "ichor"

export default test({
  place: "hall",
  play({ bot, world, player, expect }) {
    const reference = world.thing("gray_coat")
    const [x, , z] = reference.at
    const outfit = () => player.wears.map(w => w.garment).join(" ")
    expect(reference.shown && player.at[0] < x, "the wearer stands to the left of the reference")
    expect(outfit() === "leggings tee overcoat", "the coat goes over the base layers")
    bot.wait(0.3)
    const { camera } = world
    const far = camera.far
    expect(far > 3.4 && Math.abs(camera.at[0] - (x + player.at[0]) / 2) < 0.06, "both outfits start in the full-length view")
    bot.press("v")
    bot.wait(0.5)
    expect(camera.far < 2.5, "move in to inspect the collar and cuffs")
    bot.press("r")
    bot.wait(0.5)
    expect(Math.abs(camera.far - far) < 0.01, "reset to the full-length view")
    bot.press("k")
    expect(outfit() === "leggings tee", "the coat comes off on its own")
    bot.press("k")
    expect(outfit() === "leggings tee overcoat", "the coat goes back on")
    bot.press("w", 0.5)
    expect(Math.abs(player.at[2] - z) > 0.1, "the wearer can walk")
    expect(reference.at[0] === x && reference.at[2] === z, "the reference stays in place")
  },
})
