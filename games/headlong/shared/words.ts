export const WANTS = {
    sedan: ["ooh, a sedan", "just a nudge", "say hello"],
    taxi: ["TAXI!", "yellow. mine.", "take me home"],
    suv: ["so tall", "big one", "hug it"],
    van: ["parcels?", "need that van", "closer"],
    sport: ["so shiny", "touch it", "vroom?"],
    bus: ["BUS BUS BUS", "she’s huge", "all aboard"],
  },
  CALM = ["nice night", "so… cars?", "bored", "any cars?", "keep going"]
export const messages = [
  ...Object.values(WANTS).flat(),
  ...CALM,
  "hello",
  "let’s ride",
  "hey!! rude",
  "worth it",
  "again!!",
  "wheee",
  "AGAIN",
  "I LOVE YOU",
]
