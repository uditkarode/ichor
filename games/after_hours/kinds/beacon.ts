import { kind } from "ichor"

export default kind({
  model: "beacon",
  body: "thin",
  hint: () => null,
  pose: ({ world }) => {
    const on = world.time < world.state.alarm_until
    return { lit: on, turn: on ? (world.time * 300) % 360 : 0 }
  },
})
