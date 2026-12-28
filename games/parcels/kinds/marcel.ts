import { waiting } from "../shared/waiting.js"

export default waiting("Marcel", "Male_Adult_14", "parcel_marcel", {
  hello: "Hello! I'm Marcel. I have been waiting for my parcel all morning.",
  thanks: "Finally, my records are here! Thank you so much.",
  wrong: ["That parcel isn't for me. My name is Marcel.", "That's the wrong parcel again. Please read the name on it."],
})
