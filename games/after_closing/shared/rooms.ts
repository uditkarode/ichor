/** The rooms that have a light of their own, with a switch and lamps that are named after them. */
export const ROOMS = ["main", "lobby", "west", "east", "vault", "office"] as const
export type Room = (typeof ROOMS)[number]
export const isRoom = (area: string | null): area is Room => ROOMS.some(r => r === area)
