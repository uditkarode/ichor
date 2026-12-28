import { kind } from "ichor"

export default kind({
  model: "ledger",
  body: "thin",
  carry: true,
  pose: ({ world }) => ({ shown: world.thing("safe").open }),
  on: {
    taken({ by, world }) {
      by.hint("Now get back across the street")
      world.save()
    },
  },
})
