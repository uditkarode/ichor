import { character } from "ichor"

export default character({
  figure: "Female_Scan_walks_coat",
  label: "Ines",
  sight: false,
  hint: () => "Talk to Ines",
  on: { use({ world }) { world.talk("leave") } },
})
