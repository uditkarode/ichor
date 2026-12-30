/** What `ichor help` says about things that move, vehicles, climbing and swimming. */
const TOPICS: { words: RegExp; answer: object }[] = [
  {
    words: /^(platforms?|lifts?|elevators?|trains?|ferry|ferries|drawbridges?|moving|moves?|carry|crush|ways?)$/,
    answer: {
      about: "A thing with body \"still\" that moves takes along who and what stands on it, and its sides push others away. It moves by its pose, as a lift or a drawbridge that a rule starts, or along the points of `way` in its place, as a train or a ferry.",
      a_lift: "export default kind({\n  model: { box: [2, 0.15, 2], color: \"#8a8d90\" },\n  state: { floor: 0 },\n  hint: ({ self }) => self.floor ? \"Down\" : \"Up\",\n  pose: ({ self }) => ({ slide: [0, self.floor * 3, 0], seconds: 4 }),\n  on: { use({ self }) { self.floor = self.floor ? 0 : 1 } },\n})",
      a_drawbridge: "// Its model has its origin at the end that it turns around, so that `tilt` lifts the other end: parts: [{ box: [3, 0.2, 6], at: [0, 0, -3] }]\npose: ({ self }) => ({ tilt: self.up ? 70 : 0, seconds: 6 })",
      a_train: "// kinds/train.ts: travel: ({ self }) => ({ speed: self.runs ? 8 : 0, then: \"round\", wait: 6, turns: true })\n// places/city.ts: train: put(\"train\", { at: [0, 0, 0], way: [[0, 0, -40], [30, 0, -40], [30, 0, 0]] })",
      pressed: "What would press someone against a wall or the floor stops and waits until they are away. With a rule `crush({ self, by })` it goes on, and the rule says what happens to them.",
      more: "ichor help Travel, ichor help Pose",
    },
  },
  {
    words: /^(vehicles?|cars?|vans?|drives?|driv(ing|ers?)|mopeds?|scooters?|motor(bike|cycle)s?|wheels?|tires?|headlights?)$/,
    answer: {
      about: "A kind with `drives` is a car: `use` gets in, W and S are gas and brake, A and D steer, space is the hand brake, and `use` gets out where there is room. The camera goes along behind it, or is in the driver's eyes with the view \"eyes\". Its wheels turn and steer, its lamps go on in the dark, and its motor and tires are heard.",
      a_car: "// kinds/car.ts\nexport default kind({ model: \"car_red\", drives: true })\n// Models of the library that drive: car_red, car_dark, van_white, moped, scooter.",
      an_own_one: "export default kind({\n  model: \"tractor\", weight: 1800,\n  drives: {\n    wheels: [{ at: [-0.8, 0.4, -1.1], radius: 0.4, steers: true }, { at: [0.8, 0.4, -1.1], radius: 0.4, steers: true }, { at: [-0.8, 0.7, 0.9], radius: 0.7, wide: 0.4 }, { at: [0.8, 0.7, 0.9], radius: 0.7, wide: 0.4 }],\n    seats: [[0, 1.2, 0.3]], lamps: { front: [[-0.3, 1, -1.5], [0.3, 1, -1.5]] }, speed: 12, speeds_up: 2, grip: 1.3, motor: 0.7,\n  },\n})\n// In assets/tractor.ts the parts of the first wheel say that they turn with it: { cylinder: [0.4, 0.2], at: [-0.7, 0.4, -1.1], turn: [0, 0, 90], wheel: 0, material: \"rubber\" }",
      a_key: "// With a rule `use` the rule decides who gets in:\non: { use({ self, by }) { if (by.has(\"car_key\")) by.getIn(self); else by.hint(\"It is locked.\") } }",
      rules: "on: {\n  get_in({ self, by }) { if (by.is_player) self.lit = true },\n  get_out({ self, by }) { },\n  hit({ self, other, speed }) { if (speed > 8) self.wrecked = true },\n}\n// self.driver, self.riders, self.speed, and player.vehicle tell who is in what. Whoever is hit at more than 2.5 m/s falls, and gets `hit` too.",
      characters: "// kinds/courier.ts\non: { start({ self }) { self.drive(\"van\", [\"street.east\", [12, 0, 4], \"street.west\"], { speed: 9, round: true }) } }\n// They get in first, brake for whoever is in the way, and `done` tells the end. self.getIn(\"van\") takes a free seat beside the driver, self.getOut() leaves.",
      a_test: "bot.use(\"car\")\nbot.drive([\"road.middle\", \"road.end\"], { speed: 14 })\nbot.leave()",
      two_wheels: "drives: { wheels: [{ at: [0, 0.28, -0.57], radius: 0.28, wide: 0.1, steers: true }, { at: [0, 0.28, 0.57], radius: 0.28, wide: 0.1 }], seats: [[0, 0.93, 0.28]], astride: true, leans: true, motor: 1.7, speed: 14 }",
      ground: "Tires hold best on what is firm, less on trodden soil, half as well on gravel, sand and grass, and hardly on snow. The features `road` and `path` of a land are gravel. A street of asphalt is a model that lies on the ground: parts: [{ box: [7, 0.04, 120], material: { color: \"#3b3c3e\", rough: 0.9 } }].",
      doors: "`doors: true` is for what has doors: one hears them when somebody gets in or out.",
      more: "ichor help Drives",
    },
  },
  {
    words: /^(climb(s|ing|ers?)?|ladders?|vines?|ropes?|ledges?|edges?|pull(s|_up|s_up)?)$/,
    answer: {
      about: "A kind with `climb` is a ladder, a vine or a rope: \"ladder\" goes up and down it from its front and its back, and \"rope\" from all around it. `climb: true` takes that from the model, as the ladder of the library does. Whoever walks against it or uses it gets on: W goes up, S goes down, shift is faster and space jumps off. At the upper end they step onto the floor there, and whoever walks off the edge above it catches hold of it.",
      a_ladder: "// kinds/ladder.ts\nexport default kind({ model: \"ladder\", climb: true })\n// Its foot stands on the lower ground, before a wall that is about as high as it is.\nladder: put(\"ladder\", { at: [0, 0, 1.6], facing: 0 })",
      a_rope: "export default kind({ model: { box: [0.05, 4, 0.05], color: \"#a58a5a\" }, body: \"thin\", climb: \"rope\" })",
      ledges: "// game.ts\nplayer: { pulls_up: 2 }\n// Before an edge that is up to 2 meters high, space pulls the player up on it.",
      characters: "`goTo`, `follow` and `patrol` go up and down ladders where nobody can walk, between places on the ground of the level, such as below and above a cliff.",
      a_test: "bot.climb(\"ladder\")\n// bot.goTo takes ladders by itself, too: bot.goTo([0, 2.5, 0])",
      rules: "player.climbs is what they climb, or null.",
      more: "ichor help platforms, ichor help stances",
    },
  },
  {
    words: /^(swim(s|ming|mers?)?|div(e|es|ing)|float(s|ing)?|pools?|boats?|rafts?|splash(es)?)$/,
    answer: {
      about: "Lakes, rivers and the sea of a land, and pools, are water that everybody can swim in. Where it is deeper than 1.25 m the player swims: slower, down while they sneak, and up again after that. They walk out at the shore, and before an edge that is up to 0.7 m above the water space pulls them out.",
      things: "Loose things float when they are lighter than the water that they take the place of, 1000 kg for each cubic meter: a kind of 0.5 x 0.5 x 0.5 m floats up to a weight of 125 kg, and sinks above that. What floats lies still and carries whoever gets on it. A raft: export default kind({ model: { box: [2.4, 0.3, 2.4], color: \"#a07a50\" }, body: \"loose\", weight: 700 })",
      a_pool: "import { pool } from \"ichor\"\nareas: { basin: pool([2, -6], [8, -2], { deep: 1.6, walls: \"tiles\" }) }\n// Its walls are 0.15 m higher than the water, so whoever wants to get in needs steps, a ladder or `pulls_up`. `walls: null` fills a room: pool([-3, -3], [3, 3], { deep: 0.6, walls: null })",
      a_lake: "land: { features: { lake: { is: \"lake\", at: [0, -20], wide: 18, deep: 3 } } }",
      rules: "player.swims and player.dives tell where they are:\non: { tick({ self }) { if (player.dives) { self.air -= 1 / 60; if (self.air < 0) game.lose(\"You drowned.\") } else self.air = 20 } }",
      characters: "`goTo` and `follow` lead through deep water where the way around it is more than four times as long.",
      a_test: "bot.goTo(\"lake.north\")\nbot.sneak(true)\nbot.wait(2)\nexpect(player.dives, \"they are under water\")",
      more: "ichor help water, ichor help stances",
    },
  },
]
export function machineHelp(word: string): object | null {
  const found = TOPICS.find(t => t.words.test(word))
  return found ? { ok: true, ...found.answer } : null
}
