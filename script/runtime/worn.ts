/** Things that people wear or have fastened to them, and which of someone's things is in their right hand. */
import type { KindDef } from "./defs.js"
import type { V3 } from "./host.js"
import type { PersonState, ThingState, World } from "./world.js"

export type WornPlace = "head" | "forehead" | "face" | "eyes" | "back" | "belt" | "left_hand"
export interface Worn { on: WornPlace; shift?: V3; long?: boolean }

/** Where a kind is worn, how far it is moved there, to its right, up and to its front, and whether it goes across the back or down from the belt. */
export function wornOf(k: KindDef): Required<Worn> | null {
  if (!k.worn) return null
  return typeof k.worn === "string" ? { on: k.worn, shift: [0, 0, 0], long: false } : { on: k.worn.on, shift: k.worn.shift ?? [0, 0, 0], long: k.worn.long ?? false }
}
/** What is in someone's hands: the last one of their things that is not worn. */
export function inHands(w: World, p: PersonState): ThingState | null {
  for (let i = p.items.length - 1; i >= 0; i--) {
    const t = w.thing(p.items[i]!)
    if (t && !w.kindOf(t).worn) return t
  }
  return null
}
