import { place, put, zone } from "ichor"
import { fill, fire, PAUSE, throwBomb, WAVES } from "../shared/rules.js"

export default place({
  look: "dusk",
  areas: { yard: zone([-12, -15], [12, 12], { gate: [0, -14], stand: [0, 7] }), behind_gate: zone([-5, -14.5], [5, -11]) },
  things: {
    // The walls, with the gate in the north.
    north_a: put("yard_wall", { at: [-9, 0, -15.2], facing: "south" }),
    north_b: put("yard_wall", { at: [9, 0, -15.2], facing: "south" }),
    north_c: put("yard_wall", { at: [-3, 0, -17.4], facing: "south" }),
    north_d: put("yard_wall", { at: [3, 0, -17.4], facing: "south" }),
    west_a: put("yard_wall", { at: [-12.2, 0, -12], facing: "east" }),
    west_b: put("yard_wall", { at: [-12.2, 0, -6], facing: "east" }),
    west_c: put("yard_wall", { at: [-12.2, 0, 0], facing: "east" }),
    west_d: put("yard_wall", { at: [-12.2, 0, 6], facing: "east" }),
    east_a: put("yard_wall", { at: [12.2, 0, -12], facing: "west" }),
    east_b: put("yard_wall", { at: [12.2, 0, -6], facing: "west" }),
    east_c: put("yard_wall", { at: [12.2, 0, 0], facing: "west" }),
    east_d: put("yard_wall", { at: [12.2, 0, 6], facing: "west" }),
    south_a: put("yard_wall", { at: [-9, 0, 9.2], facing: "north" }),
    south_b: put("yard_wall", { at: [-3, 0, 9.2], facing: "north" }),
    south_c: put("yard_wall", { at: [3, 0, 9.2], facing: "north" }),
    south_d: put("yard_wall", { at: [9, 0, 9.2], facing: "north" }),
    // Light.
    lamp_west: put("street_lamp", { at: [-10.8, 0, -3], facing: "east" }),
    lamp_east: put("street_lamp", { at: [10.8, 0, -3], facing: "west" }),
    lantern: put("lantern", { on: "low_home" }),
    // Cover.
    low_home: put("low_wall", { at: [0, 0, 5], facing: "north" }),
    low_west: put("low_wall", { at: [-5.5, 0, 0.5], facing: "north" }),
    low_east: put("low_wall", { at: [5.5, 0, -1.5], facing: "north" }),
    low_middle: put("low_wall", { at: [0.5, 0, -6], facing: "north" }),
    crates: put("chest", { at: [-7.5, 0, -7], facing: 20 }),
    drums: put("oil_drum", { at: [7, 0, -8] }),
    drum_b: put("oil_drum", { at: [7.7, 0, -8.2] }),
    barrel_a: put("barrel", { at: [-2.8, 0, -2.5] }),
    barrel_b: put("barrel", { at: [3.2, 0, 1.8] }),
    box_a: put("loose_box", { at: [-4.2, 0, 4.6], facing: 12 }),
    box_b: put("loose_box", { at: [-4.1, 0, 3.7], facing: -8 }),
    box_c: put("loose_box", { on: "box_a" }),
    box_d: put("loose_box", { at: [2.4, 0, -9], facing: 30 }),
    box_e: put("loose_box", { at: [3.2, 0, -9.3], facing: 5 }),
  },
  start: { at: "yard.stand", facing: "north" },
  goal: ({ world }) => world.state.wave > WAVES.length,
  on: {
    start({ world, player }) { player.give(world.spawn("marker", { at: player.at })) },
    press({ key, world, player }) {
      if (key === "begin" && !world.state.begun) { world.state.begun = true; world.state.next_wave = world.time + 1.5; world.state.wave = 0 }
      if (key === "fire") fire(world, player)
      if (key === "reload") fill(world, player)
      if (key === "bomb") throwBomb(world, player)
    },
    tick({ world, player }) {
      const s = world.state
      if (!s.begun) return
      if (player.isDown("fire")) fire(world, player)
      if (s.next_wave > 0) {
        if (world.time < s.next_wave) return
        s.next_wave = 0
        s.wave += 1
        s.bombs = 3
        // Time to wipe some of the paint off.
        s.hits = Math.max(0, s.hits - 3)
        const w = WAVES[s.wave - 1]
        if (!w) return
        for (let i = 0; i < w.drones; i++) world.spawn("drone", { at: [world.random(-8, 8), 4 + i * 0.5, -14] })
        for (let i = 0; i < w.painters; i++) world.spawn("painter", { in: "behind_gate", items: ["marker", "mask"], facing: "south" })
        world.sound("whistle", "yard.gate")
      } else if (!world.all("drone").length && !world.all("painter").some(p => !p.out)) s.next_wave = world.time + PAUSE
    },
  },
})
