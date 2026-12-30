import { character } from "ichor"

export default character({
  // Not in git: this body has to lie in games/wardrobe/assets/figures/plain.
  figure: "plain",
  wear: ["jeans", "tee"],
  wardrobe: [{ any: ["jeans", "tee", "jacket"] }],
  sight: false,
})
