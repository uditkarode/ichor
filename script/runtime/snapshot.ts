/** Opaque simulation snapshots. No file, slot or player preferences here. */
import type { V3 } from "./host.js"
import { revived, saved } from "./kernels.js"
import { resting } from "./people.js"
import { Refusal } from "./refusal.js"
import type { PersonState, WorldState } from "./world.js"

const VERSION = 1
/** Whether everything is there as it was in the engine, for a place that is filled like `filled`. */
export const isExact = (k: Kept, filled: string): boolean => k.motion !== "" && k.filling === filled

/** All that has to be there again beside the state. */
export interface Kept {
  state: WorldState
  /**
   * Which filling of the place it is about. All loose things and who touches what are in `motion`, to the last bit, which only
   * fits the same one. Lightweight snapshots omit this expensive physics capture.
   */
  filling: string
  motion: string
  /** Positions of cloth points in meters for things held by a person or another thing. */
  heldShapes?: Record<string, number[]>
  /** Things that are not where the place puts them any more, and the speeds of those that move, for a place that has other things now. */
  moved: string[]
  speeds: Record<string, { speed: V3; spin: V3 }>
  /** Sounds that characters hear in the next tick. */
  heard: unknown[]
}

export function snapshot(state: WorldState, extra: Omit<Kept, "state">): string {
  return JSON.stringify({ version: VERSION, state: saved(state), ...extra })
}

export function keptIn(text: string): Kept {
  try {
    const k = JSON.parse(text) as Kept & { version: number }
    if (k?.version !== VERSION) throw new Refusal("unsupported snapshot version")
    const s = k.state
    if (typeof s.place === "string" && typeof s.time === "number" && s.shared && s.screens && s.pad && s.camera &&
        Array.isArray(s.things) && Array.isArray(s.touching) && Array.isArray(s.player.items) &&
        Array.isArray(s.people) && Array.isArray(s.timers) && Array.isArray(s.player.at) && Array.isArray(k.moved) &&
        Array.isArray(k.heard) && k.speeds && typeof k.motion === "string" && typeof k.filling === "string") {
      return { ...k, state: revived(s) }
    }
  } catch (error) { if (error instanceof Refusal) throw error }
  throw new Refusal("damaged simulation snapshot")
}

/** Lets people stand still whose task, seat or movement is about something that is not there. */
export function mended(p: PersonState, there: ReadonlySet<string>, now: number): void {
  const gone = (name: unknown): boolean => typeof name === "string" && !there.has(name)
  const { task } = p
  if (gone(task.who) || gone(task.what) || (task.name === "patrol" && !p.route.spots.length)) p.task = resting(now)
  else if (task.name === "patrol" && (task.step ?? 0) >= p.route.spots.length) task.step = 0
  if (p.act && (gone(p.act.thing) || gone(p.act.about))) p.act = null
  if (gone(p.aim?.who)) p.aim = null
  if (gone(p.seat)) { p.seat = null; p.posture = "stands" }
}
