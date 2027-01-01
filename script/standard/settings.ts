/** This module owns the storage key, the fields that persist and their defaults. */
import { audio, graphics, input, storage, ui } from "ichor"
import type { Button, Data, Display, Key } from "ichor"

const key = "settings"
export const upscalings = ["auto", "ultra_performance", "performance", "balanced", "quality", "native"] as const
export const details = ["auto", "low", "high"] as const
export const generations = ["auto", "off", "on"] as const

function record(value: Data | undefined): Readonly<Record<string, Data>> {
  return value && typeof value === "object" && !Array.isArray(value) ? value as Readonly<Record<string, Data>> : {}
}

function display(): Display {
  const saved = record(storage.read(key))
  const resolution = saved["resolution"]
  return {
    resolution: typeof resolution === "string" && /^\d{2,5}x\d{2,5}$/.test(resolution) ? resolution : "auto",
    detail: details.find(v => saved["detail"] === v) ?? "auto",
    upscaling: upscalings.find(v => saved["upscaling"] === v) ?? "auto",
    photo_look: saved["photo_look"] !== false,
  }
}

export function current() {
  const { volume, music, speech, effects } = audio
  const { mouse_speed, invert_look, stick_speed, invert_stick, rumble, bindings } = input
  const { upscaling, frame_generation, photo_look, full_screen, camera_shake } = graphics
  const { scale, subtitles, language } = ui
  return { volume, music, speech, effects, mouse_speed, invert_look, stick_speed, invert_stick, rumble, bindings,
    upscaling, frame_generation, photo_look, full_screen, camera_shake, scale, subtitles, language }
}

export function apply(values: Readonly<Record<string, Data>>): void {
  for (const [target, fields] of [
    [audio, ["volume", "music", "speech", "effects"]],
    [input, ["mouse_speed", "invert_look", "stick_speed", "invert_stick", "rumble"]],
    [graphics, ["upscaling", "frame_generation", "photo_look", "full_screen", "camera_shake"]],
    [ui, ["scale", "subtitles", "language"]],
  ] as const) {
    for (const field of fields) {
      if (values[field] === undefined) continue
      try { Reflect.set(target, field, values[field]) } catch { /* ignore unavailable values individually */ }
    }
  }
  const bindings = record(values["bindings"])
  input.resetBindings()
  for (const device of ["keys", "buttons"]) {
    for (const [action, value] of Object.entries(record(bindings[device]))) {
      if (typeof value !== "string") continue
      try { input.bind(action, value as Key | Button) } catch { /* action removed */ }
    }
  }
}

export const standardSettings = {
  display,
  start(): void { apply(record(storage.read(key))) },
  save(next: Display = {}): void {
    storage.write(key, { resolution: graphics.resolution, detail: graphics.detail, ...current(), ...next })
  },
  reset(): void {
    apply({ volume: 1, music: 1, speech: 1, effects: 1, mouse_speed: 1, invert_look: false,
      stick_speed: 1, invert_stick: false, rumble: true, upscaling: "auto", frame_generation: "auto",
      photo_look: true, full_screen: false, camera_shake: true, scale: 1, subtitles: 1 })
  },
}
