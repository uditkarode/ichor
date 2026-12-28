import { kind } from "ichor"

export default kind({
  model: "shop_counter",
  hint: ({ player }) => (player.has("bread") ? "Put the bread on the counter" : null),
  on: {
    use({ self, world, player }) {
      if (!player.has("bread")) return
      player.drop("bread")
      world.thing("bread").put({ on: self.name })
      world.state.sold = true
    },
  },
})
