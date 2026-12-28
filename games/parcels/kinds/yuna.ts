import { waiting } from "../shared/waiting.js"

export default waiting("Yuna", "scarf_girl", "parcel_yuna", {
  hello: "Hi! I'm Yuna. My parcel should come today.",
  thanks: "Yes, this is the parcel from my family! Thank you so much.",
  wrong: ["That parcel has someone else's name on it. I'm Yuna.", "That one isn't mine either. My name is Yuna."],
})
