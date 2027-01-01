/** A checkpoint policy built on the same storage and snapshots available to games. */
import { storage, thumbnails } from "ichor"
import type { World } from "ichor"
import type { Save } from "ichor/standard"

const prefix = "save_"
const key = (slot: string): string => {
  if (!slot) throw new Error("A save needs a slot name")
  return prefix + slot
}

function list(): Save[] {
  const saves: Save[] = []
  for (const { key, metadata, modified } of storage.entries()) {
    if (!key.startsWith(prefix) || !metadata || typeof metadata !== "object" || !("place" in metadata) || !("time" in metadata)) continue
    const { place, time } = metadata
    if (typeof place !== "string" || typeof time !== "number") continue
    const when = modified ? modified.slice(0, 16).replace("T", " ") + " UTC" : ""
    saves.push({ slot: key.slice(prefix.length), place, time, when, picture: thumbnails.get(key) })
  }
  return saves
}

export const standardSaves = {
  list,
  save(world: World, slot = "auto"): void {
    const name = key(slot), exact = world.paused
    world.atEnd(() => {
      const metadata = { place: world.place, time: world.time }
      storage.write(name, world.snapshot({ exact }), { metadata })
      thumbnails.capture(name)
    })
  },
  load(world: World, slot = list()[0]?.slot): void {
    if (!slot) throw new Error("There is no saved game")
    const snapshot = storage.read(key(slot))
    if (typeof snapshot !== "string") throw new Error(`No snapshot in "${slot}"`)
    world.restore(snapshot)
  },
  remove(slot: string): void {
    const name = key(slot)
    storage.remove(name)
    thumbnails.remove(name)
  },
}
