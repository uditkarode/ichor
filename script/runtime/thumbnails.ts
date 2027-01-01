/** Captures have their own names and lifetime, independent of JSON records. */
import { host } from "./host.js"
import { idOf, persistent } from "./storage.js"

let pictures = new Set<string>()
export function picturesThere(names: readonly string[]): void { pictures = new Set(names) }

export const thumbnails = Object.freeze({
  capture(name: string): void {
    const id = idOf(name)
    if (persistent()) host.thumbnail("capture", id)
  },
  get(name: string): string | null {
    const picture = `thumbnail:${idOf(name)}`
    return persistent() && pictures.has(picture) ? picture : null
  },
  remove(name: string): void {
    const id = idOf(name)
    if (persistent()) host.thumbnail("remove", id)
    pictures.delete(`thumbnail:${id}`)
  },
})
