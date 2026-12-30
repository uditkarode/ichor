/**
 * Swimming. Whoever is where the water is deep swims: slower, at the surface, and below it while they sneak. The engine moves the
 * player in water, and the ground that characters walk on goes on along the surface where the water is deep.
 */
import { host } from "./host.js"
import { mostOf } from "./stances.js"
import type { StanceState } from "./stances.js"
import type { PersonState, World } from "./world.js"

/** `before` is how they carried their body on land, `until` when the next stroke is heard, and `low` how far the surface is above their place. */
export interface SwimState { readonly before: StanceState | null; until: number; under: boolean; low: number }

/** Meters from the place of a swimmer like `ANYBODY` to the surface: of one who gets on, who lies in the water, and of one who stays, who is upright. */
const AFLOAT = 0.87, UPRIGHT = 1.35
/** Meters of water from which someone like `ANYBODY` swims, and those up to which they go on when they come to a shore. The player has the same in pkg/motion/water.blood. */
const DEEP = 1.25, SHALLOW = 0.92
/** Seconds between two strokes. */
const STROKES = 1.5
/** How high the eyes of such a swimmer are above their place. */
export const eyesIn = (lies: boolean): number => lies ? 1.12 : 1.5

/** The engine as things are placed with it. The open ground goes on along the surface of deep water, where people swim, but things
 * have no places there. */
export const onLand = (): typeof host => ({ ...host, open: (x, z) => { const y = host.open(x, z); return y === null || !host.wet() || (host.landAt(x, z).water ?? -Infinity) - y <= 0.5 ? y : null } })

/** What water does to someone. `deep` is how much of it is above their feet. */
export function wet(w: World, p: PersonState, swims: boolean, deep: number, fell = 0): void {
  if (swims && !p.swims) {
    p.swims = { before: p.stance?.name === "swim" ? null : p.stance, until: w.s.time + 0.8, under: false, low: deep }
    p.stance = { name: "swim", begun: w.s.time, about: null, to: null }
    w.emit("splash", p.at, { loud: Math.min(0.25 + fell * 0.12, 1.2) }, p.name)
  } else if (!swims && p.swims) {
    p.stance = p.swims.before
    p.swims = null
    w.emit("splash", p.at, { loud: 0.2 }, p.name)
  }
  const s = p.swims
  if (!s) return
  s.under = p === w.s.player && deep > w.s.player.height + 0.03
  if (Math.hypot(p.speed, p.side) > 0.25 && !s.under && w.s.time >= s.until) {
    s.until = w.s.time + STROKES * Math.min(mostOf(p) / Math.max(p.speed, 0.3), 2)
    w.emit("splash", p.at, { loud: 0.12 }, p.name)
  }
}

/** The same for a character, after they walked. */
export function wade(w: World, p: PersonState, dt: number): void {
  if (!host.wet()) return
  const level = p.climbs || p.rides ? null : host.water(p.at[0], p.at[2]), ground = level === null ? null : host.open(p.at[0], p.at[2])
  const swims = level !== null && level - (ground ?? p.at[1]) > (p.swims ? SHALLOW : DEEP) * w.sizeOf(p)
  if (p.swims || swims) wet(w, p, swims, swims ? level - p.at[1] : 0)
  if (!p.swims || level === null) return
  const bottom = host.floor([p.at[0], level, p.at[2]]) ?? -Infinity
  const rests = Math.min((Math.hypot(p.speed, p.side) > 0.2 ? AFLOAT : UPRIGHT) * w.sizeOf(p), level - bottom)
  p.swims.low += (rests - p.swims.low) * (1 - Math.exp(-3 * dt))
  p.at = [p.at[0], level - p.swims.low, p.at[2]]
}
