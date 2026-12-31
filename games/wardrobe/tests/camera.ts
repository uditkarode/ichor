import { test } from "ichor"

export default test({
  place: "hall",
  play({ bot, world, player, expect }) {
    const { camera } = world
    const { turn, down, far } = camera
    const facing = player.heading
    const near = (a: number, b: number) => Math.abs(a - b) < 0.01
    bot.wait(0.2)
    const middle = (player.at[0] + world.thing("varsity_jacket").at[0]) / 2
    expect(Math.abs(camera.at[0] - middle) < 0.06, "the opening view centers both jackets")
    expect(world.pointer === null, "the mouse is free to turn past both edges")
    bot.stick("right", [0.9, 0.4], 0.25)
    bot.wait(0.3)
    expect(camera.turn > turn + 10 && camera.down < down, "look right and up around the wearer")
    expect(near(player.heading, facing), "looking around leaves the wearer still")
    bot.turnWheel(-15)
    bot.wait(0.5)
    const zoomed = camera.far
    expect(zoomed < far && zoomed > far * 0.8, "one wheel notch zooms in a little")
    const high = camera.at[1]
    bot.press("q", 0.6)
    bot.wait(0.5)
    expect(camera.at[1] < high - 0.45, "lower the camera to inspect the jeans")
    bot.press("e", 0.6)
    bot.wait(0.5)
    expect(near(camera.at[1], high), "raise the camera again")
    bot.press("r")
    bot.wait(0.5)
    expect(near(camera.turn, turn) && near(camera.down, down) && near(camera.far, far), "reset to the front")
    bot.press("v")
    bot.wait(0.5)
    expect(camera.far > 3.4, "show the whole outfit")
    bot.press("v")
    bot.wait(0.5)
    const offset = () => camera.at.map((v, axis) => v - player.at[axis]!)
    const before = offset()
    bot.press("w", 0.5)
    bot.wait(0.5)
    expect(near(camera.far, far) && offset().every((v, axis) => near(v, before[axis]!)), "walking keeps the close view centered")
    bot.turnWheel(-1000)
    bot.wait(0.6)
    expect(camera.far > 0.7 && camera.far < 1, "a big scroll stops outside the clothes")
    bot.turnWheel(1000)
    bot.wait(0.6)
    expect(camera.far > 3.8 && camera.far < 4.3, "scrolling back stops inside the room")
  },
})
