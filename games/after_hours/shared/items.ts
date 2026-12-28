/** What there is to steal, what it is worth, and how the list on the screen calls it. */
export const ITEMS = {
  diamond: { name: "Blue diamond", worth: 40_000_000 },
  painting: { name: "Small painting", worth: 12_000_000 },
  dagger: { name: "Jeweled dagger", worth: 900_000 },
  horse: { name: "Bronze horse", worth: 450_000 },
  vase: { name: "Old vase", worth: 300_000 },
  clock: { name: "Gold clock", worth: 120_000 },
} as const
export type Item = keyof typeof ITEMS
export const NAMES = Object.keys(ITEMS) as readonly Item[]
export const money = (much: number): string => `$${String(much).replace(/\B(?=(\d{3})+(?!\d))/g, ",")}`
export const worth = (taken: readonly Item[]): number => taken.reduce((sum, x) => sum + ITEMS[x].worth, 0)
