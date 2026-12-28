import type { Player, Vec3, World } from "ichor"

/** Who comes with each wave. */
export const WAVES = [
  { drones: 3, painters: 0 },
  { drones: 0, painters: 2 },
  { drones: 3, painters: 2 },
  { drones: 2, painters: 3 },
  { drones: 4, painters: 4 },
] as const
/** Paint on the player that it takes to be out, and the seconds between two waves. */
export const MOST_HITS = 8
export const PAUSE = 4
/** Balls that the marker holds. */
export const BALLS = 60
/** Seconds between two balls while the button is held. */
const EVERY = 0.14

/** One ball of paint from the player's marker, if it is ready. */
export function fire(world: World, player: Player): void {
  const s = world.state
  if (!s.begun || world.stage !== "play" || player.reloads || world.time - s.fired < EVERY) return
  if (s.balls === 0) return fill(world, player)
  s.fired = world.time
  s.balls -= 1
  s.shots += 1
  player.launch("blue", 55, { spread: 0.35, kick: 0.5 })
  player.sound("pop", { loud: 0.7 })
}
/** Fills the player's marker. */
export function fill(world: World, player: Player): void {
  if (!world.state.begun || world.stage !== "play" || player.reloads || world.state.balls === BALLS) return
  world.state.balls = BALLS
  player.reload({ seconds: 1.8 })
  player.sound("click")
}
/** Throws a bomb over the crates. */
export function throwBomb(world: World, player: Player): void {
  if (!world.state.begun || world.stage !== "play" || world.state.bombs === 0) return
  world.state.bombs -= 1
  const [x, y, z] = player.facing
  world.spawn("bomb", { at: [player.at[0] + x * 0.6, player.at[1] + 1.5, player.at[2] + z * 0.6], speed: [x * 11, y * 11 + 3, z * 11] })
  player.sound("whoosh")
}
/** Points for the player, and the cross in the middle of the picture. */
export function score(world: World, points: number): void {
  world.state.points += points
  world.state.marked = world.time
}
/** Paint flies off a point in small drops. */
export function drops(world: World, at: Vec3, normal: Vec3, kind: "blue_drop" | "orange_drop", count: number): void {
  for (let i = 0; i < count; i++) {
    const side = (): number => world.random(-1.6, 1.6)
    world.spawn(kind, { at: [at[0] + normal[0] * 0.06, at[1] + normal[1] * 0.06, at[2] + normal[2] * 0.06], speed: [normal[0] * 1.5 + side(), normal[1] * 1.5 + 1.2 + side() * 0.6, normal[2] * 1.5 + side()], seconds: world.random(0.5, 1.1) })
  }
}
