import { place, put, zone } from "ichor"

export default place({
  look: "golden",
  areas: {
    lawn: zone([-6, -6], [6, 6]),
    gate: zone([-1, -8.5], [1, -7]),
    street: zone([-3, -18], [3, -15]),
  },
  things: {
    dog: put("dog", { at: [1.5, 0, 3], facing: "north" }),
    stick: put("stick", { at: [0, 0, 2.2] }),
    stranger: put("stranger", { at: "street.middle", facing: "south" }),
    kennel: put("kennel", { at: [4.6, 0, 4.4], facing: "west" }),
    wind_wheel: put("wind_wheel", { at: [-4.6, 0, 1.6], facing: "north" }),
    crate: put("crate_low", { at: [-4.8, 0, 4.6] }),
    fence_1: put("fence", { at: [-4.5, 0, -6.2], facing: "north" }),
    fence_2: put("fence", { at: [4.5, 0, -6.2], facing: "north" }),
    fence_3: put("fence", { at: [-6.2, 0, -4.5], facing: "west" }),
    fence_4: put("fence", { at: [-6.2, 0, -1.5], facing: "west" }),
    fence_5: put("fence", { at: [6.2, 0, -4.5], facing: "east" }),
    fence_6: put("fence", { at: [6.2, 0, -1.5], facing: "east" }),
  },
  start: { at: [0, 0, 4], facing: "north" },
  goal: ({ world }) => world.state.brought >= 3,
  on: { start({ player }) { player.hint("Pick up the stick and throw it for your dog Rex") } },
})
