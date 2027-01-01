import { test } from "ichor"

export default test({
  place: "home",
  play({ bot, world, expect }) {
    bot.press("return")
    const bike = world.all("bike")[0]!
    let last = world.camera.ray(0, 0).from
    // Cross the old 15 m reset points and a 60 m scenery update.
    for (let frame = 0; frame < 228; frame++) {
      bot.wait(1 / 60)
      const eye = world.camera.ray(0, 0).from
      const [right, up, back] = bike.toLocal(eye)
      expect(Math.abs(right) < 0.15 && Math.abs(back) < 0.1 && up > 0.35 && up < 0.47, "eyes stay mounted on the bike")
      expect(eye[2] < last[2] && last[2] - eye[2] < 0.3, "the camera advances smoothly across street sections")
      last = eye
    }
    expect(world.state.S > 60, "the ride crossed a street section")
  },
})
