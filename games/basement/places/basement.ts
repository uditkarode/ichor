import { place, put, room } from "ichor"

const plain = { walls: "plaster", floor: "concrete", ceiling: "concrete", height: 2.5, light: 0 } as const

export default place({
  look: { from: "night", exposure: -2.2 },
  areas: {
    hall: room("3x12 m", plain),
    cell: room("4x4 m", { ...plain, west_of: "hall", door_to: "hall", shift: 3.5 }),
    laundry: room("5x5 m", { ...plain, walls: "tiles", west_of: "hall", door_to: "hall", shift: -2.5 }),
    boiler_room: room("5x5 m", { ...plain, walls: "brick", east_of: "hall", door_to: "hall", shift: 3 }),
    storage: room("5x5 m", { ...plain, walls: "concrete", north_of: "boiler_room", door_to: ["boiler_room", "hall"] }),
    stairs: room("2x3 m", { ...plain, north_of: "hall", door_to: "hall" }),
  },
  things: {
    mattress: put("mattress", { in: "cell", corner: "south_west" }),
    crate: put("crate_low", { in: "cell", against: "west", shift: 0.8 }),
    lantern: put("lantern", { on: "crate" }),
    newspaper: put("newspaper", { next_to: "mattress", side: "east" }),
    rubbish: put("bin_bag", { in: "cell", corner: "north_west" }),

    fuse_box: put("fuse_box", { in: "hall", against: "south", shift: 0, height: 1.1 }),
    fitted_1: put("fitted_fuse", { at: [0.17, 0, 5.81], height: 1.34, state: { place: 1 } }),
    fitted_2: put("fitted_fuse", { at: [0, 0, 5.81], height: 1.34, state: { place: 2 } }),
    fitted_3: put("fitted_fuse", { at: [-0.17, 0, 5.81], height: 1.34, state: { place: 3 } }),
    stair_door: put("stair_door", { fills: "stairs.door" }),
    steps: put("steps", { in: "stairs", against: "north" }),
    sign_stairs: put("sign_stairs", { in: "hall", against: "north", height: 2.2 }),
    pipe_1: put("pipe", { in: "hall", against: "east", shift: 2.5, height: 2.15 }),
    pipe_2: put("pipe", { in: "hall", against: "east", shift: -2.5, height: 2.15 }),
    carton: put("box", { in: "hall", corner: "north_west" }),

    washer: put("washer", { in: "laundry", against: "west", shift: 0.8 }),
    washer_2: put("washer", { in: "laundry", against: "west", shift: -0.1 }),
    locker: put("locker", { in: "laundry", against: "north", shift: 0.8 }),
    locker_door: put("locker_door", { next_to: "locker", side: "front", gap: 0, facing: "south" }),
    fuse_laundry: put("fuse", { on: "locker" }),
    sign_laundry: put("sign_laundry", { in: "hall", against: "west", shift: 2.6, height: 2.2 }),

    boiler: put("boiler", { in: "boiler_room", corner: "south_east" }),
    workbench: put("workbench", { in: "boiler_room", against: "east", shift: -1 }),
    fuse_boiler: put("fuse", { on: "workbench", shift: 0.4 }),
    rubbish_2: put("bin_bag", { in: "boiler_room", corner: "south_west" }),
    sign_boiler: put("sign_boiler", { in: "hall", against: "east", shift: 3, height: 2.2 }),

    shelf: put("metal_shelf", { in: "storage", against: "north", shift: 1 }),
    shelf_2: put("metal_shelf", { in: "storage", against: "east" }),
    fuse_storage: put("fuse", { on: "shelf_2", shift: 0.3 }),
    carton_3: put("box_open", { in: "storage", corner: "south_east" }),
    crate_2: put("crate_red", { in: "storage", against: "north", shift: -1 }),
    sign_storage: put("sign_storage", { in: "hall", against: "east", shift: -2.2, height: 2.2 }),

    lamp_hall_1: put("ceiling_lamp", { at: [0, 0, -3], height: 2.4 }),
    lamp_hall_2: put("ceiling_lamp", { at: [0, 0, 3], height: 2.4 }),
    lamp_cell: put("ceiling_lamp", { at: [-3.7, 0, 3.5], height: 2.4 }),
    lamp_laundry: put("ceiling_lamp", { at: [-4.2, 0, -2.5], height: 2.4 }),
    lamp_boiler: put("ceiling_lamp", { at: [4.2, 0, 3], height: 2.4 }),
    lamp_storage: put("ceiling_lamp", { at: [4.2, 0, -2.2], height: 2.4 }),
    lamp_stairs: put("ceiling_lamp", { at: [0, 0, -7.7], height: 2.4 }),

    walker: put("walker", { at: "storage", patrol: ["storage", "hall.north", "laundry", "hall.middle", "boiler_room"], wait: 3 }),
    sack: put("sack", { at: [4.24, 0, -1], height: 1.43, facing: "north" }),
  },
  start: { at: "cell.east", facing: "lantern" },
  goal: ({ player, world }) => world.state.power && world.isIn(player, "stairs"),
  on: {
    start({ player }) { player.hint("A lantern still burns. Take it.") },
  },
})
