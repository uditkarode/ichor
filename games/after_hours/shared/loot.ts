import { kind } from "ichor"
import type { ModelName, World } from "ichor"
import { ITEMS } from "./items.js"
import type { Item } from "./items.js"

/** Something to steal. It is gone from its place once the player has it. */
export const loot = (item: Item, model: ModelName, after?: (world: World) => void) => kind({
  model,
  label: ITEMS[item].name.toLowerCase(),
  body: "thin",
  hint: () => `Take the ${ITEMS[item].name.toLowerCase()}`,
  pose: ({ world }) => ({ shown: !world.state.taken.includes(item) }),
  on: {
    use({ self, world }) {
      if (world.state.taken.includes(item)) return
      world.state.taken = [...world.state.taken, item]
      self.sound(item === "diamond" ? "chime" : "wood", { loud: 0.15, only_player: true })
      after?.(world)
    },
  },
  events: { back({ world }) { world.camera.zoom(1, { seconds: 0.8 }) } },
})
