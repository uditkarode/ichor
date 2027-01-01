/** Plain JSON values scoped to one game and player. Keys are independent of
 * simulation state. Tests, bots and replays use an isolated memory backend. */
import type { Data, Storage, StorageEntry } from "ichor"
import { host } from "./host.js"
import { Refusal } from "./refusal.js"

interface Row { id: string; head: string; modified: string }
let memory: Map<string, string> | null = null
let active = false

export function useStorage(player: boolean): void {
  memory = player ? null : new Map()
  active = true
}

export const persistent = (): boolean => active && memory === null

const valid = /^[a-zA-Z0-9_-]{1,96}$/
export function idOf(key: string): string {
  if (typeof key !== "string" || !valid.test(key)) throw new Refusal("a storage key needs 1 to 96 letters (A-Z or a-z), digits, _ or -")
  return `data_${[...key].map(c => c.charCodeAt(0).toString(16)).join("")}`
}
const keyOf = (id: string): string => id.slice(5).replace(/../g, pair => String.fromCharCode(parseInt(pair, 16)))

function encode(value: Data): string {
  try {
    return JSON.stringify(value, (_, x: unknown) => {
      if (x === null || typeof x === "string" || typeof x === "boolean" || Number.isFinite(x) || Array.isArray(x) ||
          (typeof x === "object" && (Object.getPrototypeOf(x) === Object.prototype || Object.getPrototypeOf(x) === null))) return x
      throw new Refusal("storage needs plain JSON data with finite numbers")
    })
  } catch (error) {
    if (error instanceof Refusal) throw error
    throw new Refusal("storage needs plain JSON data without cycles")
  }
}

function ready(): void {
  if (!active) throw new Refusal("storage is available in game callbacks, after modules have loaded")
}

export const storage: Storage = {
  read(key) {
    ready()
    const id = idOf(key)
    const raw = memory ? memory.get(id) : host.storage("read", id) || undefined
    if (raw === undefined) return undefined
    const at = raw.indexOf("\n")
    if (at >= 0) {
      try { return JSON.parse(raw.slice(at + 1)) as Data } catch { /* damaged */ }
    }
    throw new Refusal(`storage key "${key}" contains damaged JSON`)
  },
  write(key, value, options) {
    ready()
    const id = idOf(key), head = encode(options?.metadata ?? null)
    if (head.length > 8192) throw new Refusal("storage metadata is limited to 8192 characters")
    const raw = `${head}\n${encode(value)}`
    if (memory) { memory.delete(id); memory.set(id, raw) }
    else host.storage("write", `${id}\n${raw}`)
  },
  remove(key) {
    ready()
    const id = idOf(key)
    if (memory) memory.delete(id)
    else host.storage("remove", id)
  },
  list() {
    ready()
    const ids = memory ? [...memory.keys()] : JSON.parse(host.storage("list")) as string[]
    return ids.map(keyOf).filter(key => valid.test(key)).sort()
  },
  entries() {
    ready()
    const rows = memory
      ? [...memory].reverse().map(([id, raw]) => ({ id, head: raw.slice(0, raw.indexOf("\n")), modified: null }))
      : JSON.parse(host.storage("entries")) as Row[]
    const result: StorageEntry[] = []
    for (const { id, head, modified } of rows) {
      const key = keyOf(id)
      if (!valid.test(key)) continue
      let metadata: Data = null
      try { metadata = JSON.parse(head) as Data } catch { /* allow listing and deleting damaged entries */ }
      result.push({ key, metadata, modified })
    }
    return result
  },
}
Object.freeze(storage)
