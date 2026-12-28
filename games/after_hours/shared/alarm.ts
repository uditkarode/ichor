import type { World } from "ichor"

/** Rings the alarm. Both guards run to the main hall, each to one side of it, and look around until it ends. */
export function alarm(world: World) {
  const s = world.state
  if (world.time < s.alarm_until) return
  s.alarm_until = world.time + 14
  s.alarms += 1
  world.sound("alarm", "main.middle", { loud: 0.12, only_player: true })
  world.camera.shake(0.4)
  world.thing("bruno").send("alarm")
  world.thing("hana").send("alarm")
}
