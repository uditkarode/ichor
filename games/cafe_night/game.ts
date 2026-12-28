import { game } from "ichor"
export default game({ title: "Night at the café", first: "cafe_night", state: { alarm: false, seen: 0 }, player: { view: "eyes" }, keys: { throw: "q" } })
