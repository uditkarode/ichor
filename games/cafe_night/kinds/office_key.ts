import { kind } from "ichor"
import { standardSaves } from "ichor/standard"

export default kind({ model: "key", carry: true, body: "thin", on: { taken({ world }) { standardSaves.save(world) } } })
