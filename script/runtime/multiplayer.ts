/** Live client state. Worlds can change without reopening the connection. */
import type { Data, Multiplayer, MultiplayerEvent } from "ichor"
import { host } from "./host.js"
import { Refusal } from "./refusal.js"

let available = false, title = "", status: Multiplayer["status"] = "offline"
let peer = 0, address = "", hosting = false, generation = 0
const peers = new Set<number>()
const states = new Map<string, MultiplayerEvent>()
const slot = (key: string, owner: number, target: number) => owner + ":" + target + ":" + key

function reset(): void {
  generation++
  peers.clear()
  states.clear()
  peer = 0
  address = ""
  hosting = false
  status = "offline"
}

export function useMultiplayer(live: boolean, game: string): void {
  reset()
  available = live
  title = game
}

function open(kind: "join" | "host", where: string, protocol = title, secure = false, serverName = "", invite = ""): boolean {
  if (!available) return false
  host.multiplayer({ kind, address: where, protocol, secure, server_name: serverName, invite })
  reset()
  status = "connecting"
  hosting = kind === "host"
  address = where
  return true
}

function request(command: { kind: string; target: number; key?: string; data?: Data }): boolean {
  if (!available || status !== "connected") return false
  if (!Number.isSafeInteger(command.target) || command.target < 0) throw new Refusal("a recipient must be a peer number or zero")
  host.multiplayer(command)
  return true
}

export const multiplayer: Multiplayer = {
  get available() { return available },
  get status() { return status },
  get peer() { return peer },
  get address() { return address },
  get hosting() { return hosting },
  get invite() { return available && hosting && status === "connected" ? host.multiplayerInvite() : "" },
  get peers() { return [...peers] },
  get states() { return [...states.values()] },
  get(key, owner = 0, target = 0) { return states.get(slot(key, owner, target))?.data },
  host(where, protocol) { return open("host", where, protocol) },
  join(where, protocol) { return open("join", where, protocol) },
  hostTLS(where, protocol) { return open("host", where, protocol, true) },
  joinTLS(where, trust, protocol) { return open("join", where, protocol, true, trust.serverName, trust.invite) },
  reconnect() {
    if (!available || peer === 0 || status === "connecting") return false
    host.multiplayer({ kind: "reconnect" })
    generation++
    peers.clear()
    states.clear()
    status = "connecting"
    return true
  },
  leave() {
    if (available && status !== "offline") host.multiplayer({ kind: "leave" })
    reset()
  },
  send(data, target = 0) { return request({ kind: "message", target, data }) },
  publish(key, data, target = 0) { return request({ kind: "state", key, target, data }) },
  remove(key, target = 0) { return request({ kind: "remove", key, target }) },
}

/** The native client withholds a snapshot until ready. Install that prefix
 * without firing callbacks for historical joins or state. Only live changes
 * after ready produce individual notifications. */
export function receive(events: readonly MultiplayerEvent[], notify: (event: MultiplayerEvent) => void): void {
  const session = generation
  const ready = events.findIndex(e => e.kind === "ready")
  if (ready >= 0) { peers.clear(); states.clear() }
  for (let i = 0; i < events.length && session === generation; i++) {
    const event = events[i]!
    const { kind, peer: id, key, target } = event
    switch (kind) {
      case "ready":
        status = "connected"
        peer = id
        address = key
        peers.add(id)
        break
      case "join": case "resume": peers.add(id); break
      case "disconnect": peers.delete(id); break
      case "leave":
        peers.delete(id)
        for (const [name, entry] of states) if (entry.peer === id || entry.target === id) states.delete(name)
        break
      case "state": states.set(slot(key, id, target), event); break
      case "remove": states.delete(slot(key, id, target)); break
      case "disconnected":
        status = "disconnected"
        peer = id
        if (id === 0) hosting = false
        peers.clear()
        states.clear()
        break
    }
    if (i >= ready) notify(event)
  }
}
