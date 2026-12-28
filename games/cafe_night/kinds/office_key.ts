import { kind } from "ichor"

export default kind({ model: "key", carry: true, body: "thin", on: { taken({ world }) { world.save() } } })
