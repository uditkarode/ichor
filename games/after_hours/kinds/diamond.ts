import { loot } from "../shared/loot.js"

export default loot("diamond", "blue_diamond", world => {
  world.camera.zoom(1.5, { seconds: 0.5 })
  world.camera.shake(0.2)
  world.thing("diamond").after(1.1, "back")
})
