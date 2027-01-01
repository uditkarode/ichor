import type { SoundName, Thing, World } from "ichor"
import { audio } from "ichor"
import { clamp, damp, rain } from "./road.js"
export const big = (kind: string) => kind === "bus" || kind === "van"
export function sound(world: World, name: SoundName, loud = 1, pan = 0) {
  const [x, y, z] = world.camera.ray(0, 0).from
  world.sound(name, [x + pan, y, z - 0.7], { only_player: true, loud: loud * 0.68 })
}

export function mix(world: World, bike: Thing) {
  const r = world.state,
    playing = r.mode === "ride",
    speed = r.speed / 24
  const loop = (name: SoundName, loud: number) => {
    bike.sound(name, { loud, only_player: true, on: loud > 0 })
  }
  // The score stays on the same beat through menus, restarts and pauses.
  const volume = r.mode === "pause" ? 0.19 : playing ? 0.8 : 0.49
  if (volume !== r.musicVolume) {
    world.music("hl_score", { loud: volume, seconds: 0.55 })
    r.musicVolume = volume
  }
  // Five bars of percussion shift against the 28-bar score. Keep time even
  // when the layer is silent so bringing it back never restarts the rhythm.
  const energy = playing ? clamp((r.speed - 8) / 18 + r.chain * 0.13) * r.slow : 0
  r.rhythm = damp(r.rhythm, energy, 3, world.dt)
  bike.sound("hl_hats", { loud: audio.music ** 2 * r.rhythm * 1.4, only_player: true, on: true })
  loop("hl_tyre", playing ? speed * 0.064 : 0)
  loop("hl_wind", playing ? (0.01 + speed * speed * 0.13) * r.slow : 0.004)
  loop("hl_rumble", 0.014 + r.trainNear * 0.24)
  loop("hl_rainn", rain(r.light) * 0.06)
  loop("hl_pressure", playing ? r.pull * 0.042 * (1 - r.hot) : 0)
  loop("hl_danger", playing ? r.pull * r.hot * 0.09 : 0)
}
