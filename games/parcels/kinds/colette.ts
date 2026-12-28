import { waiting } from "../shared/waiting.js"

export default waiting("Colette", "Female_Adult_15", "parcel_colette", {
  hello: "Bonjour! I'm Colette. Do you have a parcel for me?",
  thanks: "My new teapot is here! Thank you, you made my day.",
  wrong: ["Can't you read? My name is Colette, and this parcel is for someone else.", "That's the wrong parcel again! Mine says Colette on it."],
})
