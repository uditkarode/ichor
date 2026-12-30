import { place, put, room } from "ichor"

const height = 3.9
const all = { height, light: 0, trim: "#d9cfba", outside: "#6d675c" } as const

export default place({
  look: { from: "night", exposure: -0.3, adapts: 0.42, fog: 0.004, warmth: 0.55 },
  land: { size: 90, ground: "gravel", beyond: "flat" },
  areas: {
    main: room("12x8 m", { ...all, walls: "wall_green", floor: "herringbone_parquet" }),
    lobby: room("12x5.4 m", { ...all, south_of: "main", door_to: { to: "main", wide: 2.6, high: 2.7 }, walls: "wall_cream", floor: "floor_tiles_06", windows: [{ side: "south", wide: 2.2, high: 2.5, low: 0.4, shift: -3.6 }, { side: "south", wide: 2.2, high: 2.5, low: 0.4, shift: 3.6 }] }),
    west: room("6.6x13.6 m", {
      ...all, west_of: "main", door_to: [{ to: "main", wide: 1.4, high: 2.5 }, { to: "lobby", wide: 1.4, high: 2.5 }], shift: 2.8, walls: "wall_red", floor: "dark_parquet",
      windows: [{ side: "west", wide: 1.3, high: 2.4, low: 0.6, shift: -4.4 }, { side: "west", wide: 1.3, high: 2.4, low: 0.6, shift: 0 }, { side: "west", wide: 1.3, high: 2.4, low: 0.6, shift: 4.4 }],
    }),
    east: room("6.6x13.6 m", {
      ...all, east_of: "main", door_to: [{ to: "main", wide: 1.4, high: 2.5 }, { to: "lobby", wide: 1.4, high: 2.5 }], shift: 2.8, walls: "wall_blue", floor: "dark_parquet",
      windows: [{ side: "south", wide: 1.6, high: 2.4, low: 0.6 }],
    }),
    vault: room("6x4.8 m", { ...all, north_of: "main", door_to: { to: "main", wide: 1.2, high: 2.3 }, walls: "#7c858b", floor: "vault_floor", trim: "steel" }),
    office: room("4.6x3.8 m", { ...all, north_of: "east", door_to: "east", walls: "#8b8f78", floor: "oak" }),
  },
  things: {
    // Light switches
    switch_main: put("switch", { in: "main", against: "south", shift: 2.2, height: 1.1 }),
    switch_lobby: put("switch", { in: "lobby", against: "north", shift: -2.2, height: 1.1 }),
    switch_west: put("switch", { in: "west", against: "east", shift: -1.2, height: 1.1 }),
    switch_east: put("switch", { in: "east", against: "west", shift: 1.2, height: 1.1 }),
    switch_vault: put("switch", { in: "vault", against: "south", shift: 1.2, height: 1.1 }),
    switch_office: put("switch", { in: "office", against: "south", shift: -1.2, height: 1.1 }),

    // Main hall
    vault_door: put("vault_door", { fills: "vault.door" }),
    washington: put("washington", { in: "main", against: "north", shift: -3.6, height: 0.95 }),
    andes: put("andes", { in: "main", against: "north", shift: 3.6, height: 1.15 }),
    aristotle: put("aristotle", { in: "main", against: "east", shift: -2.4, height: 1.05 }),
    harvesters: put("harvesters", { in: "main", against: "east", shift: 2.4, height: 1.1 }),
    rope_1: put("rope", { at: [-4.5, 0, -2.9] }),
    rope_2: put("rope", { at: [-2.7, 0, -2.9] }),
    rope_3: put("rope", { at: [3.6, 0, -2.9] }),
    whale_stand: put("low_plinth", { at: "main.middle" }),
    whale: put("bronze_whale_statue", { on: "whale_stand", facing: "west" }),
    bench_1: put("bench", { at: [-3.4, 0, 0.6], facing: "north" }),
    bench_2: put("bench", { at: [3.4, 0, 0.6], facing: "north" }),
    horse_stand: put("plinth", { in: "main", corner: "south_east" }),
    horse: put("horse", { on: "horse_stand", facing: "west" }),
    plant_1: put("potted_plant", { in: "main", corner: "south_west" }),
    light_washington: put("spot_wall", { at: [-3.6, 3.4, -1.7], facing: "north" }),
    light_andes: put("spot_wall", { at: [3.6, 3.4, -1.7], facing: "north" }),
    light_aristotle: put("spot_wall", { at: [3.75, 3.4, -2.4], facing: "east" }),
    light_harvesters: put("spot_wall", { at: [3.75, 3.4, 2.4], facing: "east" }),
    light_whale: put("spot_down", { at: [0, 3.5, 0] }),
    watcher: put("watcher", { in: "main", against: "north", shift: 1.25, height: 3.1 }),
    camera_light: put("camera_light", { at: [1.25, 3.02, -3.4], facing: "south" }),
    beacon_main: put("beacon", { at: [-1.2, 3.5, -3], facing: "south" }),

    // Vault
    laser_1: put("laser", { at: [0, 0, -5.9] }),
    laser_2: put("laser", { at: [0, 0, -7.1], state: { late: 2.1 } }),
    post_1: put("laser_post", { in: "vault", against: "west", shift: -0.7 }),
    post_2: put("laser_post", { in: "vault", against: "east", shift: 0.7 }),
    post_3: put("laser_post", { in: "vault", against: "west", shift: 0.5 }),
    post_4: put("laser_post", { in: "vault", against: "east", shift: -0.5 }),
    diamond_stand: put("plinth", { in: "vault", against: "north" }),
    diamond: put("diamond", { on: "diamond_stand" }),
    locker_1: put("locker", { in: "vault", corner: "north_west" }),
    locker_2: put("locker", { next_to: "locker_1", side: "right" }),
    safe: put("safe", { in: "vault", corner: "north_east" }),
    light_diamond: put("spot_cold", { at: [0, 3.5, -8.4], state: { room: "vault" } }),

    // West wing
    shield: put("kite_shield", { in: "west", against: "north", height: 1 }),
    estoc_1: put("antique_estoc", { in: "west", against: "north", shift: -1, height: 0.95 }),
    estoc_2: put("antique_estoc", { in: "west", against: "north", shift: 1, height: 0.95 }),
    pareja: put("pareja", { in: "west", against: "north", shift: -2.3, height: 1.1 }),
    rembrandt: put("rembrandt", { in: "west", against: "north", shift: 2.3, height: 1.1 }),
    dagger_plinth: put("plinth", { at: "west.middle" }),
    dagger: put("dagger", { on: "dagger_plinth", facing: 225 }),
    saber: put("wooden_handle_saber", { in: "west", against: "east", shift: 1.9, height: 1.2 }),
    hammer: put("ornate_war_hammer", { in: "west", against: "east", shift: 2.5, height: 1.3 }),
    mace: put("ornate_medieval_mace", { in: "west", against: "east", shift: 3.1, height: 1.3 }),
    musicians: put("musicians", { in: "west", against: "east", shift: -5, height: 1.1 }),
    case_1: put("case", { at: [-9.5, 0, -0.9], facing: "south" }),
    old_sword: put("sword", { on: "case_1", facing: "east" }),
    katana: put("antique_katana_01", { in: "west", against: "east", shift: 1.3, height: 1.2 }),
    case_2: put("case", { at: [-9.5, 0, 6.6], facing: "south" }),
    small_vase_1: put("ceramic_vase_01", { on: "case_2", shift: -0.4 }),
    small_vase_2: put("small_brass_vase", { on: "case_2", shift: 0.35 }),
    vase_stand: put("plinth", { in: "west", corner: "south_east" }),
    vase: put("vase", { on: "vase_stand" }),
    gothic: put("gothic_statue", { in: "west", corner: "south_west" }),
    light_shield: put("spot_wall", { at: [-9.5, 3.4, -1.7], facing: "north", state: { room: "west" } }),
    light_dagger: put("spot_down", { at: [-9.5, 3.5, 2.8], state: { room: "west" } }),
    light_arms: put("spot_wall", { at: [-8.45, 3.4, 5.9], facing: "east", state: { room: "west" } }),
    light_gothic: put("spot_down", { at: [-11.6, 3.5, 8.3], state: { room: "west" } }),
    beacon_west: put("beacon", { at: [-9.5, 3.5, 1] }),

    // East wing
    fortune_teller: put("fortune_teller", { in: "east", against: "east", shift: -5, height: 1.05 }),
    wheat_field: put("wheat_field", { in: "east", against: "east", shift: -2.6, height: 1.15 }),
    painting: put("painting", { in: "east", against: "east", shift: 0, height: 1.3 }),
    madame_x: put("madame_x", { in: "east", against: "east", shift: 2.6, height: 0.8 }),
    apples: put("apples", { in: "east", against: "east", shift: 5, height: 1.15 }),
    straw_hat: put("straw_hat", { in: "east", against: "north", shift: -2, height: 1.3 }),
    partition: put("partition", { at: [9, 0, 2.8], facing: "west" }),
    oxbow: put("oxbow", { at: [9, 1.02, 2.99], facing: "south" }),
    light_oxbow: put("spot_wall", { at: [9, 3.4, 5.1], facing: "north", state: { room: "east" } }),
    bench_3: put("bench", { at: [10.4, 0, -2], facing: "east" }),
    bench_4: put("bench", { at: [10.4, 0, 7.2], facing: "east" }),
    bust_stand_2: put("plinth", { in: "east", corner: "south_west" }),
    bust_2: put("bust", { on: "bust_stand_2", facing: "north" }),
    ray_stand: put("plinth", { in: "east", corner: "north_east" }),
    ray: put("bronze_ray_statue", { on: "ray_stand", facing: "west" }),
    light_fortune: put("spot_wall", { at: [10.6, 3.4, -2.2], facing: "east", state: { room: "east" } }),
    light_wheat: put("spot_wall", { at: [10.6, 3.4, 0.2], facing: "east", state: { room: "east" } }),
    light_vermeer: put("spot_wall", { at: [10.6, 3.4, 2.8], facing: "east", state: { room: "east" } }),
    light_madame: put("spot_wall", { at: [10.6, 3.4, 5.4], facing: "east", state: { room: "east" } }),
    light_apples: put("spot_wall", { at: [10.6, 3.4, 7.8], facing: "east", state: { room: "east" } }),
    beacon_east: put("beacon", { at: [9, 3.5, -1] }),

    // Office
    desk: put("metal_office_desk", { in: "office", against: "north" }),
    keycard: put("keycard", { on: "desk", shift: 0.7 }),
    monitor: put("monitor", { on: "desk", shift: -0.2, facing: "south" }),
    desk_lamp: put("desk_lamp", { on: "desk", shift: -0.75 }),
    desk_chair: put("office_chair", { next_to: "desk", side: "front", facing: "desk" }),
    cabinet: put("filing_cabinet", { in: "office", corner: "north_east" }),
    clock: put("clock", { on: "cabinet", facing: "south" }),
    light_office: put("spot_down", { at: [9, 3.5, -5.8], state: { room: "office" } }),

    // Lobby
    counter: put("reception", { in: "lobby", against: "east", shift: -0.6, gap: 1 }),
    sign: put("museum_sign", { in: "lobby", against: "north", height: 3 }),
    gulf_stream: put("gulf_stream", { in: "lobby", against: "north", shift: 3.9, height: 1.2 }),
    moonlight: put("moonlight", { in: "lobby", against: "north", shift: -4, height: 1.1 }),
    bust_stand_1: put("plinth", { in: "lobby", corner: "south_east" }),
    bust_1: put("bust", { on: "bust_stand_1", facing: "west" }),
    sofa: put("sofa_02", { in: "lobby", against: "south", shift: 0 }),
    plant_2: put("potted_plant", { in: "lobby", corner: "south_west" }),
    plant_3: put("potted_plant", { in: "lobby", corner: "north_west" }),
    chandelier: put("chandelier_01", { at: [0, 2.9, 7] }),
    light_lobby: put("spot_down", { at: [0, 3.6, 8.3], state: { room: "lobby" } }),
    light_gulf: put("spot_wall", { at: [3.9, 3.4, 6.4], facing: "north", state: { room: "lobby" } }),
    light_moonlight: put("spot_wall", { at: [-4, 3.4, 6.4], facing: "north", state: { room: "lobby" } }),
    tin_1: put("tin", { on: "counter", shift: -0.4, hidden: true }),
    tin_2: put("tin", { on: "counter", shift: 0, hidden: true }),
    tin_3: put("tin", { on: "counter", shift: 0.4, hidden: true }),

    moon_east_1: put("moon", { at: [8.2, 3.7, 0.6] }),
    moon_east_2: put("moon", { at: [8.2, 3.7, 6.2] }),
    moon_west_1: put("moon", { at: [-10.6, 3.7, 0.6] }),
    moon_west_2: put("moon", { at: [-10.6, 3.7, 6.2] }),
    moon_main: put("moon", { at: [-2.4, 3.7, 1.8] }),
    moon_lobby: put("moon", { at: [2.6, 3.7, 8] }),

    // The street in front
    street_lamp_1: put("street_lamp", { at: [-5.5, 0, 13.2] }),
    street_lamp_2: put("street_lamp", { at: [7, 0, 13.2] }),
    car: put("car_dark", { at: [0.6, 0, 13.6], facing: "west" }),

    torch_bruno: put("torch_light", { on: "bench_1" }),
    torch_hana: put("torch_light", { on: "bench_3" }),
    light_ines: put("spot_wall", { at: [-3, 3.4, 5.5], facing: "south", state: { room: "lobby" } }),
    ines: put("ines", { at: [-3.6, 0, 7.9], facing: "east" }),
    bruno: put("bruno", { at: "main.west" }),
    hana: put("hana", { at: "east.north" }),
  },
  start: { at: [-2, 0, 7.9], facing: "ines" },
  goal: ({ world }) => world.state.took > 0,
  on: {
    start({ world }) {
      world.thing("bruno").give("torch_bruno")
      world.thing("hana").give("torch_hana")
      if (world.state.begun) world.talk("plan")
    },
    enter({ who, area, world, player }) {
      if (who.name === "bruno" || who.name === "hana") who.send("comes_in")
      if (who.is_player && area === "vault" && !world.state.told_lasers) {
        world.state.told_lasers = true
        player.hint("Wait until the lasers turn off, then walk through.")
      }
    },
  },
})
