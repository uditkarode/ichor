/** A connection belongs to the running client. It can outlive a place. */
import type {
  Data, Multiplayer, MultiplayerClock, MultiplayerEvent, MultiplayerOptions, MultiplayerPayload,
  MultiplayerProgress, MultiplayerQueue, MultiplayerStats, MultiplayerStream, SendOptions,
} from "ichor"
import { host } from "./host.js"
import { Refusal } from "./refusal.js"

export type NetworkInput = Omit<MultiplayerEvent, "kind" | "bytes"> & { kind: MultiplayerEvent["kind"] | "quality" }
type Quality = {
  stats: MultiplayerStats
  queue: MultiplayerQueue
  streams: readonly MultiplayerStream[]
  estimate: MultiplayerClock | null
  progress: MultiplayerProgress
  features: number
}

let available = false, title = "", status: Multiplayer["status"] = "offline"
let peer = 0, address = "", hosting = false, generation = 0, checkpoint = 0, nextTransfer = 1
let now = 0, quality: Quality | null = null, mtu = 0
const peers = new Set<number>()
const states = new Map<string, MultiplayerEvent>()
const slot = (key: string, owner: number, target: number) => owner + ":" + target + ":" + key

function reset(): void {
  generation++
  peers.clear()
  states.clear()
  peer = checkpoint = mtu = now = 0
  quality = null
  address = ""
  hosting = false
  status = "offline"
}

export function useMultiplayer(live: boolean, game: string): void {
  reset()
  available = live
  title = game
}

function open(kind: "join" | "host", where: string, protocol = title, secure = false, options?: MultiplayerOptions,
              serverName = "", invite = ""): boolean {
  if (!available) return false
  const age = options?.maxUpdateAge ?? 0
  if (!Number.isFinite(age) || age < 0) throw new Refusal("maxUpdateAge must be nonnegative seconds")
  if (!host.multiplayer({
    kind, address: where, protocol, secure, server_name: serverName, invite,
    datagrams: !!options?.datagrams, required: options?.datagrams === "required", max_age: age, credentials: options?.credentials ?? null,
  })) return false
  reset()
  status = "connecting"
  hosting = kind === "host"
  address = where
  return true
}

function id(n: number, name: string, max = Number.MAX_SAFE_INTEGER): number {
  if (!Number.isSafeInteger(n) || n < 0 || n > max) throw new Refusal(name + " must be an integer from 0 to " + max)
  return n
}

function bytesOf(data: MultiplayerPayload): Uint8Array | undefined {
  if (data instanceof Uint8Array) return data
  if (data instanceof ArrayBuffer) return new Uint8Array(data)
  return undefined
}

function request(kind: "message" | "update" | "state" | "remove", target: number, payload: MultiplayerPayload,
                 key = "", options?: SendOptions, lifetime = 0, datagram = false): boolean {
  if (!available || status !== "connected") return false
  if (datagram && !multiplayer.supportsDatagramState) return false
  if (kind === "update") {
    if (mtu === 0) return false
    if (!(lifetime > 0 && Number.isFinite(lifetime))) throw new Refusal("an update needs a positive lifetime in seconds")
  }
  const bytes = bytesOf(payload)
  if (kind === "update" && bytes && bytes.byteLength > mtu) throw new Refusal("datagram payload exceeds " + mtu + " bytes")
  const priority = options?.priority === "urgent" ? 0 : options?.priority === "background" ? 2 : 1
  return host.multiplayer({
    kind, target: id(target, "target"), key, datagram, data: bytes ? null : payload as Data, binary: !!bytes,
    stream: id(options?.stream ?? 0, "stream", 65535), priority, lifetime, id: id(options?.tag ?? 0, "tag"),
  }, bytes)
}

export const multiplayer: Multiplayer = {
  get available() { return available },
  get status() { return status },
  get peer() { return peer },
  get address() { return address },
  get hosting() { return hosting },
  get invite() { return available && hosting && status === "connected" ? host.multiplayerInvite() : "" },
  get peers() { return status === "connected" ? [...peers] : [] },
  get states() { return status === "connected" ? [...states.values()] : [] },
  get progress() {
    if (!quality || status === "disconnected") return null
    return { ...quality.progress, applied: states.size }
  },
  get now() { return now },
  get clock() {
    const e = quality?.estimate
    if (status !== "connected" || !e) return null
    const age = now - e.local
    if (age < 0 || age > 10) return null
    return { local: now, remote: e.remote + age * (1 + e.drift), uncertainty: e.uncertainty + age * 0.001, drift: e.drift }
  },
  get stats() { return quality?.stats ?? null },
  get gameQueue() { return quality?.queue ?? null },
  get streams() { return quality?.streams ?? [] },
  get supportsDatagrams() { return !!((quality?.features ?? 0) & 1) },
  get supportsDatagramState() { return !!((quality?.features ?? 0) & 4) },
  get maxDatagramBytes() { return status === "connected" ? mtu : 0 },
  get(key, owner = 0, target = 0) {
    if (status !== "connected") return undefined
    const event = states.get(slot(key, owner, target))
    return event?.bytes ?? event?.data
  },
  host(where, protocol, options) { return open("host", where, protocol, false, options) },
  join(where, protocol, options) { return open("join", where, protocol, false, options) },
  hostTLS(where, protocol, options) { return open("host", where, protocol, true, options) },
  joinTLS(where, trust = {}, protocol, options) {
    return open("join", where, protocol, true, options, trust.serverName, trust.invite)
  },
  reconnect(credentials) {
    if (!available || peer === 0 || status === "connecting") return false
    if (!host.multiplayer({ kind: "reconnect", checkpoint, renew: credentials !== undefined, credentials: credentials ?? null })) return false
    generation++
    peers.clear()
    quality = null
    mtu = 0
    status = "connecting"
    return true
  },
  leave() {
    if (available && status !== "offline" && !host.multiplayer({ kind: "leave" })) throw new Refusal("multiplayer command queue full")
    reset()
  },
  send(data, target = 0, options) { return request("message", target, data, "", options) },
  update(data, target = 0, options) { return request("update", target, data, "", options, options?.lifetime ?? 0.1) },
  publish(key, data, target = 0, options) { return request("state", target, data, key, undefined, 0, options?.datagram) },
  remove(key, target = 0) { return request("remove", target, null, key) },
  transfer(data, target = 0, stream = 0) {
    if (!available || status !== "connected") return false
    const bytes = bytesOf(data)
    if (!bytes?.byteLength) throw new Refusal("a transfer needs a nonempty binary payload")
    const command = { kind: "transfer", id: nextTransfer, stream: id(stream, "stream", 65535), target: id(target, "target"), binary: true }
    if (!host.multiplayer(command, bytes, true)) return false
    return nextTransfer++
  },
  cancel(transfer) {
    return available && status === "connected" && host.multiplayer({ kind: "cancel", id: id(transfer, "transfer ID") })
  },
}

const change = (e: NetworkInput) => e.kind === "state" || e.kind === "remove"

/** Consume all buffers before a callback can leave this session. On replay the
 * next tick must read the same buffers even if a callback ends this batch. */
export function receive(input: readonly NetworkInput[], at: number, notify: (event: MultiplayerEvent) => void): void {
  now = at
  const session = generation
  const events = input.map(e => ({ ...e, bytes: e.binary ? host.multiplayerBytes() : null }))
  for (let i = 0; i < events.length && session === generation; i++) {
    const current = events[i]!
    if (current.kind === "quality") {
      quality = current.data as unknown as Quality
      mtu = quality?.stats.mtu ?? 0
      continue
    }
    const event = current as MultiplayerEvent
    const { kind, peer: sender, key } = event
    if (change(event)) {
      let end = i
      while (end < events.length && change(events[end]!) && events[end]!.batch === event.batch) {
        const record = events[end++]! as MultiplayerEvent
        const name = slot(record.key, record.peer, record.target)
        if (record.kind === "remove") states.delete(name)
        else states.set(name, record)
      }
      checkpoint = event.batch
      if (status === "connected") for (let j = i; j < end && session === generation; j++) notify(events[j]! as MultiplayerEvent)
      i = end - 1
      continue
    }
    switch (kind) {
      case "sync":
        status = "connecting"
        peer = sender
        peers.clear()
        checkpoint = event.batch
        if (key !== "resume") states.clear()
        break
      case "ready":
        status = "connected"
        peer = sender
        address = key
        checkpoint = event.batch
        peers.add(sender)
        break
      case "join": case "resume":
        peers.add(sender)
        if (status !== "connected") continue
        break
      case "disconnect": peers.delete(sender); break
      case "leave":
        peers.delete(sender)
        if (event.batch) checkpoint = event.batch
        for (const [name, entry] of states) if (entry.peer === sender || entry.target === sender) states.delete(name)
        break
      case "transport": mtu = event.sequence; break
      case "disconnected":
        status = "disconnected"
        peer = sender
        if (sender === 0) { hosting = false; states.clear() }
        peers.clear()
        if (quality?.stats.connected) quality = null
        mtu = 0
        break
    }
    notify(event)
  }
}
