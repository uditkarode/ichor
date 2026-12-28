import { game } from "ichor"

export default game({
  title: "Parcels",
  first: "street",
  state: { started: false, stopped: null as number | null },
  player: { view: "behind", figure: "Delivery_Male_01", walk: 2, run: 4.5 },
})
