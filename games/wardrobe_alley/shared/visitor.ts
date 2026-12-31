import { FULL } from "./camera.js"

export const FRONT = { ...FULL, far: 3.25 }
export const BASE = ["leggings", "tee"] as const
export const COATED = [...BASE, "overcoat"] as const
