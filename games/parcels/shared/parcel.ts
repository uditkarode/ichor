import { model } from "ichor"
import type { Color, Part, Vec3 } from "ichor"

/** A wrapped parcel with a band around it and the name of who gets it, on its front, its back and its top. */
export const parcel = (name: string, [width, height, depth]: Vec3, look: { paper: Color; band: Color }) => {
  const label: Part = {
    parts: [
      { box: [0.2, 0.09, 0.002], material: { of: "paper", color: "#f6f2e8" } },
      { text: name, height: 0.027, at: [0, 0.031, -0.002], material: { color: "#23262b", rough: 0.8 } },
    ],
  }
  const band = { of: "cloth", color: look.band } as const
  return model({
    size: [width, height, depth],
    made_of: "wood",
    hold: { grip: "two_hands", at: [0, height / 2, 0] },
    parts: [
      { box: [width - 0.006, height - 0.006, depth - 0.006], round: 0.006, at: [0, 0.003, 0], material: { of: "paper", color: look.paper } },
      { box: [0.03, height, depth], round: 0.002, at: [width / 2 - 0.06, 0, 0], material: band },
      { parts: [label], at: [-0.03, height / 2 - 0.045, -depth / 2 + 0.002] },
      { parts: [label], at: [-0.03, height / 2 - 0.045, depth / 2 - 0.002], turn: [180, 0, 0] },
      { parts: [label], at: [-0.03, height - 0.002, 0.045], turn: [0, 90, 0] },
    ],
  })
}

