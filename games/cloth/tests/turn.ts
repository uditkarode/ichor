import { test } from "ichor"

export default test({
  place: "room",
  play({ bot, world, expect }) {
    const { turn, down } = world.camera
    // Both are in the picture from the start, and neither hides the other.
    bot.clickOn("hooks")
    bot.clickOn("lamp")
    bot.hold("right_click")
    bot.clickOn([0.5, 1.1, -1.5])
    bot.hold("right_click", false)
    expect(Math.abs(world.camera.turn - turn) > 2 || Math.abs(world.camera.down - down) > 2, "the view turns around the lamp with the mouse")
    expect(world.camera.down >= 2 && world.camera.down <= 62, "and stays above the floor")
  },
})
