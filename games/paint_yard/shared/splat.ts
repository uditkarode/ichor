import { each } from "ichor"
import type { Part } from "ichor"

/** A flat splash of paint with some drops around it. */
export const splash = (color: `#${string}`): Part[] => [
  { cylinder: [0.075, 0.004], at: [0, 0, 0], material: { color, rough: 0.12 } },
  each(7, i => {
    const far = 0.075 + ((i * 37) % 11) * 0.006
    const wide = 0.012 + ((i * 53) % 7) * 0.003
    return { cylinder: [wide, 0.004], at: [Math.sin(i * 0.9) * far, 0, Math.cos(i * 0.9) * far], material: { color, rough: 0.12 } }
  }),
]
