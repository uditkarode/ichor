import { place, put, room } from "ichor"

const wall = "#8c3b34"

export default place({
  look: { from: "night", exposure: -0.4 },
  areas: {
    main: room("10x7 m", { walls: "#3f5a52", floor: "oak", height: 3.2, light: 0 }),
    lobby: room("10x5 m", { south_of: "main", door_to: "main", walls: "#d8cfbb", floor: "tiles", height: 3.2, light: 0 }),
    west: room("6x12 m", { west_of: "main", door_to: ["main", "lobby"], shift: 2.5, walls: wall, floor: "walnut", height: 3.2, light: 0 }),
    east: room("6x12 m", { east_of: "main", door_to: ["main", "lobby"], shift: 2.5, walls: "#3b4a6b", floor: "walnut", height: 3.2, light: 0 }),
    vault: room("5x3.6 m", { north_of: "main", door_to: "main", walls: "concrete", floor: "steel", height: 3.2, light: 0 }),
    office: room("4x3.4 m", { north_of: "east", door_to: "east", walls: "#cfc7b4", floor: "oak", height: 3.2, light: 0 }),
  },
  things: {
    switch_main: put("light", { in: "main", against: "south", shift: 1.2, height: 1.1 }),
    switch_lobby: put("light", { in: "lobby", against: "north", shift: -1.2, height: 1.1 }),
    switch_west: put("light", { in: "west", against: "east", shift: 0.9, height: 1.1 }),
    switch_east: put("light", { in: "east", against: "west", shift: 0.9, height: 1.1 }),
    switch_vault: put("light", { in: "vault", against: "south", shift: 1.2, height: 1.1 }),
    switch_office: put("light", { in: "office", against: "south", shift: -1.2, height: 1.1 }),

    lamp_main_west: put("lamp", { at: "main.west", height: 3, state: { room: "main" } }),
    lamp_main_east: put("lamp", { at: "main.east", height: 3, state: { room: "main" } }),
    lamp_lobby: put("lamp", { at: "lobby.middle", height: 3, state: { room: "lobby" } }),
    lamp_west_north: put("lamp", { at: "west.north", height: 3, state: { room: "west" } }),
    lamp_west_south: put("lamp", { at: "west.south", height: 3, state: { room: "west" } }),
    lamp_east_north: put("lamp", { at: "east.north", height: 3, state: { room: "east" } }),
    lamp_east_south: put("lamp", { at: "east.south", height: 3, state: { room: "east" } }),
    lamp_vault: put("lamp", { at: "vault.middle", height: 3, state: { room: "vault" } }),
    lamp_office: put("lamp", { at: "office.middle", height: 3, state: { room: "office" } }),

    vault_door: put("vault_door", { fills: "vault.door" }),
    vault_stand: put("pedestal", { in: "vault", against: "north" }),
    diamond: put("diamond", { on: "vault_stand" }),
    desk: put("desk", { in: "office", against: "north" }),
    keycard: put("keycard", { on: "desk", shift: 0.4 }),
    desk_chair: put("office_chair", { next_to: "desk", side: "front", facing: "desk" }),
    cabinet: put("filing_cabinet", { in: "office", corner: "north_east" }),

    statue_main_1: put("statue", { at: "main.middle" }),
    bench_main_1: put("bench", { next_to: "statue_main_1", side: "west", gap: 1.3, facing: "north" }),
    bench_main_2: put("bench", { next_to: "statue_main_1", side: "east", gap: 1.3, facing: "north" }),
    picture_main_1: put("painting", { in: "main", against: "north", shift: -3.2, height: 1.35 }),
    picture_main_2: put("painting", { in: "main", against: "north", shift: 3.2, height: 1.35 }),
    plant_main_1: put("potted_plant", { in: "main", corner: "north_west" }),
    plant_main_2: put("potted_plant", { in: "main", corner: "south_east" }),

    mask_stand: put("pedestal", { in: "west", against: "north" }),
    mask: put("mask", { on: "mask_stand", facing: "south" }),
    statue_west_1: put("statue", { in: "west", against: "west", shift: 2.6 }),
    statue_west_2: put("statue", { in: "west", against: "west", shift: -2.6 }),
    west_case_1: put("bookcase", { at: "west.middle", facing: "south" }),
    bench_west: put("bench", { in: "west", against: "west" }),
    picture_west: put("painting", { in: "west", against: "south", height: 1.35 }),

    portrait: put("portrait", { in: "east", against: "east", shift: 1.5, height: 1.25 }),
    statue_east_1: put("statue", { at: "east.middle" }),
    bench_east: put("bench", { in: "east", against: "east", shift: -1.8 }),
    picture_east_1: put("painting", { in: "east", against: "east", shift: -4.2, height: 1.35 }),
    picture_east_2: put("painting", { in: "east", against: "south", height: 1.35 }),
    plant_east: put("potted_plant", { in: "east", corner: "south_east" }),

    counter: put("desk", { in: "lobby", against: "south", shift: 2.6 }),
    plant_lobby: put("potted_plant", { in: "lobby", corner: "south_west" }),
    rug: put("rug", { at: "lobby.middle" }),
    bench_lobby: put("bench", { in: "lobby", against: "south", shift: -2.4 }),
    tin_1: put("tin", { on: "counter", shift: -0.3, hidden: true }),
    tin_2: put("tin", { on: "counter", shift: 0, hidden: true }),
    tin_3: put("tin", { on: "counter", shift: 0.3, hidden: true }),

    torch_bruno: put("torch_light", { on: "bench_main_1" }),
    torch_hana: put("torch_light", { on: "bench_east" }),
    ines: put("ines", { in: "lobby", against: "south", shift: 1.3, facing: "north" }),
    bruno: put("bruno", { at: "main.east" }),
    hana: put("hana", { at: "east.north" }),
  },
  start: { at: "lobby.south", facing: "ines" },
  goal: ({ world }) => world.state.took > 0,
  on: {
    start({ world }) {
      world.thing("bruno").give("torch_bruno")
      world.thing("hana").give("torch_hana")
      if (world.state.tries === 0) world.play("opening"); else world.talk("plan")
    },
    enter({ who }) { if (who.name === "bruno" || who.name === "hana") who.send("comes_in") },
  },
})
