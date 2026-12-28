import type { Color, World } from "ichor"

export const SECONDS = 180

export const ROUND = [
  { name: "Colette", who: "colette", parcel: "parcel_colette", color: "#c98f86", where: "Next to the green door, past the gallery" },
  { name: "Marcel", who: "marcel", parcel: "parcel_marcel", color: "#b58a56", where: "At the end of the café street" },
  { name: "Yuna", who: "yuna", parcel: "parcel_yuna", color: "#5f86a8", where: "Next to the red shop, behind the archway" },
] as const satisfies readonly { name: string; who: string; parcel: string; color: Color; where: string }[]

export const delivered = (world: World): number => ROUND.filter(r => world.thing(r.who).got).length

/** The clock stops with the last delivery. */
export const secondsLeft = (world: World): number => Math.max(0, SECONDS - (world.state.stopped ?? world.time))

export const clock = (seconds: number): string => {
  const all = Math.ceil(seconds)
  return `${Math.floor(all / 60)}:${String(all % 60).padStart(2, "0")}`
}
