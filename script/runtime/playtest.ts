/** The development runner reads the view installed in this script VM.
 * There is no listener in the game and no access to server state. */
import type { Data, MultiplayerEvent } from "ichor"
import { multiplayer as net } from "./multiplayer.js"
import { host } from "./host.js"

type Entry = { cursor: number; bytes: number; event: Record<string, unknown> }
type Capture = { bodies: boolean; cursor: number; mark: number; bytes: number; dropped: number; entries: Entry[]; reason: string }
let log: Capture | undefined

function hex(bytes: Uint8Array): string {
  let s = ""
  for (const byte of bytes) s += byte.toString(16).padStart(2, "0")
  return s
}

/** Log only the events dispatched to a live game callback. Replay and
 * ordinary play never enable this buffer. Body capture is a separate opt-in. */
export function noteLocal(e: MultiplayerEvent): void {
  if (!log) return
  if (e.kind === "disconnected") log.reason = e.key
  if (e.kind === "ready") log.reason = ""
  const cursor = ++log.cursor
  const event: Record<string, unknown> = {
    cursor, kind: e.kind, peer: e.peer, target: e.target, key: e.key, stream: e.stream, priority: e.priority,
    sequence: e.sequence, batch: e.batch, datagram: e.datagram, received: e.received, binary: e.binary,
    byteLength: e.bytes?.length ?? 0,
  }
  let bytes = 0
  if (log.bodies) {
    if (e.bytes) {
      if (e.bytes.length <= 32768) {
        event["hex"] = hex(e.bytes)
        bytes = e.bytes.length * 2
      } else event["omitted"] = true
    } else if (e.data !== null) {
      const body = JSON.stringify(e.data)
      if (body.length <= 65536) {
        event["data"] = JSON.parse(body)
        bytes = body.length
      } else event["omitted"] = true
    } else event["data"] = null
  }
  while (log.entries.length >= 256 || log.bytes + bytes > 524288) {
    const old = log.entries.shift()!
    log.bytes -= old.bytes
    log.dropped = old.cursor
  }
  log.entries.push({ cursor, bytes, event })
  log.bytes += bytes
}

interface Setup {
  capture: boolean
}
interface Connect {
  hosting: boolean
  secure: boolean
  address: string
  invite: string
  protocol: string
  datagrams: boolean
  credentials: Data
}
interface Action {
  op: string
  key?: string
  data?: Data
  target?: string
  owner?: string
  stream?: number
  datagram?: boolean
  record?: string
  event?: Record<string, unknown>
  exists?: boolean
  after?: number
  path?: string
}
interface Local {
  setup?: Setup
  connect?: Connect
  action?: Action
  peers?: Record<string, number>
}

const has = (object: object, name: string) => Object.prototype.hasOwnProperty.call(object, name)

function field(value: unknown, path: string): unknown {
  if (!path) return value
  for (const part of path.split(".")) {
    if (!value || typeof value !== "object" || !has(value, part)) return undefined
    value = (value as Record<string, unknown>)[part]
  }
  return value
}

function payload(value: unknown): unknown {
  if (!(value instanceof Uint8Array)) return value
  if (value.length > 262144) throw new Error("binary observation exceeds 256 KiB")
  return { hex: hex(value) }
}

/** Commands arrive only from the parent over the child's control pipe.
 * Connection settings and the invite are never part of an observation. */
export function localControl(text: string, title: string, shared: unknown): unknown {
  const { setup, connect, action, peers } = JSON.parse(text) as Local
  if (setup) {
    log = { bodies: setup.capture, cursor: 0, mark: 0, bytes: 0, dropped: 0, entries: [], reason: "" }
    return { ok: true, title }
  }
  try {
    if (!log) throw new Error("local controls are inactive")
    const accepted = (ok: boolean) => {
      if (!ok) throw new Error("client refused the command in state " + net.status)
      return { ok: true, cursor: log!.cursor }
    }
    if (connect) {
      const { hosting, secure, address, protocol, invite, credentials, datagrams } = connect
      const options = { credentials, datagrams }
      if (hosting) return accepted(secure ? net.hostTLS(address, protocol, options) : net.host(address, protocol, options))
      return accepted(secure ? net.joinTLS(address, { invite }, protocol, options) : net.join(address, protocol, options))
    }
    if (!action) throw new Error("missing local action")
    const peer = (name?: string): number => {
      if (name === undefined) return 0
      if (!peers || !has(peers, name)) throw new Error("unknown client " + name)
      return peers[name]!
    }
    const { op, record, owner, target, event, after, key, data, stream, datagram } = action
    if (op === "mark") { log.mark = log.cursor; return { ok: true, cursor: log.cursor } }
    if (op === "interrupt") return accepted(net.status === "connected" && host.multiplayer({ kind: "interrupt" }))
    if (op === "reconnect") return accepted(net.reconnect())
    if (op === "send") return accepted(net.send(data ?? null, peer(target), { stream: stream ?? 0 }))
    if (op === "update") return accepted(net.update(data ?? null, peer(target), { stream: stream ?? 0 }))
    if (op === "publish" || op === "remove") {
      if (!key) throw new Error("expected a nonempty key")
      return accepted(op === "remove" ? net.remove(key, peer(target)) : net.publish(key, data ?? null, peer(target), { datagram: datagram ?? false }))
    }
    const summary = {
      status: net.status, peer: net.peer, peers: net.peers.slice().sort((a, b) => a - b),
      hosting: net.hosting, mtu: net.maxDatagramBytes, datagrams: net.maxDatagramBytes > 0, cursor: log.cursor, droppedThrough: log.dropped,
      reason: log.reason,
    }
    if (op === "status") return { ok: true, ...summary }
    const path = action.path ?? (op === "compare" && record === undefined && !event ? "states" : "")
    let value: unknown
    let available = true, binary: boolean | undefined
    if (record !== undefined) {
      available = net.status === "connected"
      const current = net.get(record, peer(owner), peer(target))
      binary = current instanceof Uint8Array
      value = field(payload(current), path)
    } else if (event || path === "events") {
      if (event && !log.bodies && (path === "hex" || path === "data" || path.startsWith("data.") || has(event, "data") || has(event, "hex"))) {
        throw new Error("use capture=1 to inspect event bodies")
      }
      const start = after ?? log.mark
      if ((after !== undefined || log.mark > 0 || action.exists === false) && start < log.dropped) throw new Error("event cursor expired, dropped through " + log.dropped)
      const entries = log.entries.filter(entry => entry.cursor > start)
      if (event) {
        const filter = { ...event }
        for (const k of ["peer", "target"]) if (typeof filter[k] === "string") filter[k] = peer(filter[k] as string)
        const keys = Object.keys(filter)
        for (const key of keys) {
          if (!["cursor", "kind", "peer", "target", "key", "stream", "priority", "sequence", "batch", "datagram",
            "received", "binary", "byteLength", "hex", "data", "omitted"].includes(key)) throw new Error("unknown event field " + key)
          if (typeof filter[key] === "object" && filter[key] !== null) throw new Error("use path and equals to test a structured field")
        }
        for (let i = entries.length - 1; i >= 0; i--) {
          const e = entries[i]!.event
          if (keys.every(k => has(e, k) && e[k] === filter[k])) { value = field(e, path); break }
        }
      } else value = entries.map(entry => entry.event)
    } else if (path === "states") {
      available = net.status === "connected"
      value = net.states.slice().sort((a, b) => a.peer - b.peer || a.target - b.target ||
        (a.key < b.key ? -1 : a.key > b.key ? 1 : 0)).map(e => ({
          owner: e.peer, target: e.target, key: e.key, binary: e.binary, value: payload(e.bytes ?? e.data),
        }))
    } else if (path) {
      const sources = { ...summary, game: shared, stats: net.stats, queue: net.gameQueue, progress: net.progress, streams: net.streams }
      if (!has(sources, path.split(".")[0]!)) throw new Error("unknown observation path " + path)
      value = field(sources, path)
    } else value = summary
    return { ok: true, cursor: log.cursor, available, found: value !== undefined, binary, value }
  } catch (error) {
    return { ok: false, why: error instanceof Error ? error.message : "local control failed" }
  }
}
