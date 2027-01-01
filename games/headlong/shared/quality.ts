import { storage } from "ichor"

export const upscaling = ["performance", "balanced", "native"] as const

export function savedTier() {
  const tier = storage.read("quality")
  return tier === 0 || tier === 1 ? tier : 2
}

export function display() {
  // Ichor can't switch to native resolution while the DLSS 5 photo effect is loaded.
  return { upscaling: upscaling[savedTier()], photo_look: false }
}
