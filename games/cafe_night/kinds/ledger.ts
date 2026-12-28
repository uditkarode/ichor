import { kind } from "ichor"

export default kind({
  model: "ledger",
  label: "account book",
  body: "thin",
  carry: true,
  pose: ({ world }) => ({ shown: world.thing("safe").open }),
  on: {
    taken({ by, world }) {
      by.hint("Now go back across the street")
      world.save()
    },
  },
})
