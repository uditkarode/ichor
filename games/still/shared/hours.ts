import type { Look } from "ichor"

/** What the light can be. The world stands still, and only the hour changes. */
export const HOURS: readonly { readonly name: string; readonly look: Look }[] = [
  { name: "After the rain", look: { from: "overcast", wind: 0, wet: 1, fog: 0.003, outside: "none" } },
  { name: "Dusk", look: { from: "dusk", wind: 0, sun: { height: -3, heading: 260 }, clouds: 0.6, wet: 0.7, fog: 0.002, outside: "none" } },
  { name: "Night", look: { from: "night", wind: 0, wet: 0.7, fog: 0.002, outside: "none" } },
  { name: "Midday", look: { from: "clear", wind: 0, sun: { height: 60, heading: 200 }, clouds: 0.5, fog: 0.001, outside: "none" } },
]
