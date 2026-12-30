import type { Color, Fabric, Vec3 } from "ichor"

export const FABRICS: readonly Fabric[] = ["silk", "cotton", "wool", "denim"]
export const COLORS: readonly Color[] = ["#a01828", "#d8791c", "#e6d9bd", "#1f6b4a", "#1f4f96", "#5a2a6e"]
/** Where the cloth begins, flat in the air and half a meter above the globe. */
export const OVER_THE_LAMP: Vec3 = [0, 1.42, -1.85]
