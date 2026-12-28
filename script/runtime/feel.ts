/** How a game feels, in numbers beside those of known games. */

/**
 * Speeds are in meters a second, from the source of games that are played through the eyes of someone on foot, where a unit
 * is an inch: Half-Life 2 (walk 150 and 190, run 320, crouch a third of 190), Doom 3 (walk 140, run 220, crouch 80) and The Dark
 * Mod, which is about sneaking (walk 70, run 2.12 times that, creep 0.44 times that). People walk at 1.1 to 1.65.
 *
 * `quiet` is the longest time in seconds in which nothing happens to someone who goes for the goal. Left 4 Dead lets its players
 * rest for 30 to 45 seconds before the next thing comes.
 *
 * `strong_lose` and `weak_lose` are the parts of the tries that are lost. In the 168 levels of a game that sold well, players
 * got through in a tenth to all of their tries.
 */
const HALF_LIFE = "https://github.com/ValveSoftware/source-sdk-2013/blob/master/src/game/server/hl2/hl2_player.cpp"
const DOOM = "https://github.com/id-Software/DOOM-3/blob/master/neo/game/gamesys/SysCvar.cpp"
const DARK_MOD = "https://github.com/stgatilov/darkmod_src/blob/trunk/game/gamesys/SysCvar.cpp"
const WALKING = "https://en.wikipedia.org/wiki/Preferred_walking_speed"
const LEFT_4_DEAD = "https://steamcdn-a.akamaihd.net/apps/valve/2009/ai_systems_of_l4d_mike_booth.pdf"
const LEVELS = "https://arxiv.org/abs/2008.12937"

const USUAL = {
  walk: { low: 1.1, high: 4.9, says: "m/s", change: "player: { walk: 1.6 } in game.ts", sources: [WALKING, HALF_LIFE] },
  run: { low: 3.7, high: 8.2, says: "m/s", change: "player: { run: 4 } in game.ts", sources: [DARK_MOD, HALF_LIFE] },
  sneak: { low: 0.7, high: 2.1, says: "m/s", change: "player: { sneak: 0.9 } in game.ts", sources: [DARK_MOD, DOOM] },
  quiet: { low: 0, high: 45, says: "s without anything that happens", change: "put something on the way, or make the way shorter", sources: [LEFT_4_DEAD] },
  strong_lose: { low: 0, high: 0.9, says: "of the tries of strong players are lost", change: "give the player more time, more ways or a slower opponent", sources: [LEVELS] },
  weak_lose: { low: 0, high: 0.9, says: "of the tries of weak players are lost", change: "give the player more time, more ways or a slower opponent", sources: [LEVELS] },
} as const

export type Felt = { readonly [K in keyof typeof USUAL]?: number | undefined }

/** The numbers, and in `outside` those that known games don't have. */
export function feel(felt: Felt): object {
  const names = (Object.keys(USUAL) as (keyof typeof USUAL)[]).filter(n => felt[n] !== undefined)
  const round = (x: number): number => Math.round(x * 100) / 100
  const outside = names.filter(n => round(felt[n]!) < USUAL[n].low || round(felt[n]!) > USUAL[n].high)
  return {
    ...Object.fromEntries(names.map(n => [n, round(felt[n]!)])),
    ...(outside.length ? { outside: outside.map(n => ({ why: `${n}: ${round(felt[n]!)} ${USUAL[n].says}, where ${USUAL[n].low} to ${USUAL[n].high} is usual`, example: USUAL[n].change, sources: USUAL[n].sources })) } : {}),
  }
}
