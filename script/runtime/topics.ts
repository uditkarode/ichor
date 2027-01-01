/** What `ichor help` says about words that are no names in ichor.d.ts: the commands, the sounds, the figures, and lamps. */
import { standingIn } from "./areas.js"
import type { Scene } from "./areas.js"
import type { Library } from "./library.js"
import { animalTopic } from "./animals.js"
import { effectsHelp } from "./effects.js"
import { clothesHelp } from "./clothes.js"
import { patternHelp } from "./patterns.js"
import { FEATURES } from "./land.js"
import { GESTURES } from "./moves.js"
import { machineHelp } from "./machines.js"
import { COVERS, FAINT, SOUNDS } from "./sounds.js"
import type { Recording } from "./recordings.js"
import { readClips, STANCES } from "./stances.js"

/** Each command in one line, with an example. `game=FOLDER` is the folder that the shell is in when it is left out. */
export const COMMANDS: Record<string, { about: string; more?: string; example: string }> = {
  new: { about: "Begins a game in a new folder: one room, one kind and one test", example: "ichor new games/lighthouse" },
  brief: { about: "The game on one screen: places, kinds, characters, tests, the last try, what is done, and what the human marked", example: "ichor brief game=games/cafe_night" },
  help: { about: "What there is to know about a word", example: "ichor help kind" },
  find: { about: "Lists the models or materials that fit a few words, of the game, the library and Poly Haven, and changes nothing", more: "kind=model|material and size=WxHxD narrow it down. What is in the library can be put by its name, and ichor make fetches one of the others.", example: 'ichor find "bread oven"' },
  make: { about: "Finds a model or a material by a few words, or writes a box that holds its place", more: "It looks in the game, the library and Poly Haven. The answer has its name and its size. picture=FILE.png saves how it looks from all sides, and size=WxHxD, name=, kind=model|material and from=library|polyhaven|box narrow it down. A material from Poly Haven needs like=, how it sounds, and wide= where Poly Haven does not say how large its pictures are. A placeholder box needs size=.", example: 'ichor make "mossy stone floor" like=stone game=games/cafe_night picture=out/chair.png' },
  add: { about: "Makes a figure for the game out of a model of a person or an animal, or a movement for all people out of the animation in a file, or writes the script of a model file for you to fill in", more: 'add model assets/FILE.glb lists the materials, nodes, clips and pictures of a file, and what has to be stated about it, and writes assets/NAME.ts with empty fields. `hold` in its answer tells the ways that a hand can have it. `unread` has the fields in its extras that do nothing here. For a person use a skinned .fbx with figure.json, a .glb, a .gltf or a .vrm. ichor help bodies tells how a model says what its bones and materials are. add clip FILE.fbx lists takes. Give figure= and name= to use the bones of an installed FBX for an in-place action. It accepts a file with just the animated armature and defaults to speed=0 loops=no height=file hangs=none. For glTF, add clip needs name= for what the game calls it, does= for what someone does in it, speed= for how many meters a second it goes ahead, 0 when it stays, and loops=yes|no. hangs=left|right|both|none names the hands that hang beside the body, are on the hips or move freely around it, which then go aside for someone wider or in more clothes. A hand that touches a thigh, the face or the other hand, or that is held up, is none of these. When a hand is so for a part of the clip, say from which second to which: hangs={"left": true, "right": [[0, 1.5], [2, 3]]}, in seconds of the file as begin= and end= are. The answer has `still_open` as long as that is not said. clip= is the one to take when the file has several, and begin= and end= cut it in seconds. height= says what is as high as the game has it: ground for the lower foot, which it is when left out, seat, water, or file for the ground of the file at y = 0. stands=1.2,2 says between which seconds of the clip the lower foot is on the ground. The game has it as self.act("salute"), and as self.stance("wade") when way= says how the body goes on in it: ichor help stance. Look at the pictures in out/NAME.png before you use it.', example: 'ichor add clip salute.glb game=games/cafe_night name=salute does="salutes with the right hand" speed=0 loops=no' },
  check: { about: "Tells everything that is wrong at once: `check body FILE` with a model of a person that ichor add character would take, and `check clothes FILE` with a garment. For an FBX the latter lists skinned surfaces by material and piece number", more: "It changes nothing. ichor help bodies tells what a body needs, and ichor help patterns how to write a garment, whose patterns are in NAME.garment.json. When nothing is wrong with one it tells how many pieces and seams it has and what it weighs.", example: "ichor check body downloads/thief.glb" },
  try: { about: "Checks the types, whether all things fit where they go, and plays all tests, in seconds and without a picture", more: "A place without a test runs for one second, to find rules that fail. place=NAME looks at one place only, test=WORD at the tests with that in their name, and seed=N gives world.random other numbers. Each mistake has the line, the right names and an example. Each test has 20 seconds, and `timeout: 60` in its file gives it more. `unread` lists fields in the extras of model files from elsewhere that do nothing here, such as a misspelt one. It is ok when `ok` is true and each place has its goal reached by a test.", example: "ichor try game=games/cafe_night" },
  run: { about: "Runs a piece of TypeScript at the first moment of a place, and tells what it returns", more: "The code can use world, player, bot and level, as in a test. Nothing that it changes stays. It has 20 seconds, and timeout=60 gives it more. place=NAME is for another place than the first one, mark=N for the moment that the human marked, and replay=FILE runs a call of a kernel again.", example: "ichor run 'bot.take(\"key\"); return player.items' game=games/cafe_night" },
  plan: { about: "Draws a place from above with the names of all areas, things, characters and their ways, and tells the same as text", more: "Names of areas behind it show those alone, larger. place=NAME is for another place than the first one, and out=FILE.png says where the picture goes. Things without room for their name have a number that the text explains.", example: "ichor plan hall kitchen game=games/cafe_night" },
  bots: { about: "Lets many players play by themselves and tells where they got stuck, what failed, and what nobody ever used", more: "place=, runs=, seconds= and seed= can be told. Without runs= it takes about a minute at most, for all places together. Each finding has the replay that shows it.", example: "ichor bots game=games/cafe_night" },
  done: { about: "Tries the whole game, and when that is ok writes the sentence into journal.md, which brief tells", more: "mark=N takes a mark of the human off the list.", example: "ichor done 'The guard hears a glass that breaks' game=games/cafe_night" },
  pack: { about: "Makes a folder and a zip of the game that people start with a double click, without any tools", more: "for=mac|windows|linux says for which system, and out=FOLDER where it goes, which is out/pack in the game otherwise. It runs `ichor try` first and refuses a game with mistakes, unless anyway=1 is there. Only what the game uses goes inside: the answer has its size and the largest parts in megabytes, and textures=1024 makes pictures smaller. icon.png beside game.ts is the icon. Files of the game's own say who made them, or it is refused: a model, a material with pictures or a scene with `credit` in its script, a figure in the file itself, and all others, such as sounds, pictures and movements, with a line in credits.txt beside game.ts. It has the name of the file without its ending, a colon, who made it and the license: `radio, bell: made for this game`.", example: "ichor pack game=games/cafe_night for=windows" },
  play: { about: "Opens the game in a window for a human", more: "place=NAME begins in another place. Files that change are read again while it runs, and what goes on stays. The M key marks a moment, which brief lists then. Commands of `ichor do` work with it too.", example: "ichor play game=games/cafe_night" },
  serve: { about: "Runs the game without a window, for `ichor do`", more: "It takes some seconds to begin, prints a line when it is ready and runs until `ichor do quit`, so start it in the background. name=NAME lets several run side by side, and then each command is ichor do name=NAME .... size=1280x720 makes it faster. Files that change are read again while it runs.", example: "ichor serve game=games/cafe_night size=1280x720 name=mine" },
  do: { about: "Sends a command to the game that runs: look at it, press keys, take pictures", more: "In a game these are of use: game tells what goes on, set state.fuses=3 safe.open=true changes the state so that a late moment can be looked at, shot out=FILE.png takes a picture, press w seconds=1 holds a key, put bar.middle puts the player somewhere, look right=30 turns the view, click \"Again\" presses a button, screens tells what the screens show, replay TEST pictures=6 strip=1 shows a test, strip of=guard count=8 shows a movement, cost tells what a frame takes and which rules take most of it, mark, restart and quit. `ichor do help shot` tells more about one of them.", example: "ichor do shot out=out/now.png" },
  mcp: { about: "Offers all this as tools of the Model Context Protocol", example: "ichor mcp game=games/cafe_night" },
}

/** What a material of a person can be, as tools/figure_told.py reads it. */
const BODY_WORDS = {
  skin: "bare skin", eyes: "eyeballs", hair: 'hair, beards and brows. "runs": "u" or "v" says which way it runs on its texture', lashes: "eyelashes", mouth: "teeth, tongue and gums", nails: "nails",
  glasses: "glasses", cloth: "what is woven, knitted or of leather. It needs a fabric, and threads or bolt", thing: "anything else, with the metal, roughness and glass of its file",
}
const BODY = `// thief.body.json, beside thief.glb
{
  "bones": { "hips": "Hips", "spine": "Spine", "chest": "Chest", "neck": "Neck", "head": "Head", "leftUpperArm": "Arm.L", ... },
  "person": "man",
  "materials": { "Body": { "is": "skin" }, "Coat": { "is": "cloth", "fabric": "wool", "threads": "hang" }, "Buckle": { "is": "thing" } },
  "face": { "blinkLeft": "Blink_L", "blinkRight": "Blink_R", "aa": null, "mouthSmileLeft": null, "mouthSmileRight": null },
  "about": "a thin man in a long gray coat", "source": "https://example.com/thief", "license": "CC BY 4.0"
}`

/** Tenths of a second that each sound lasts. */
const LASTS: Record<string, number> = {
  steps: 3, door: 8, lock: 4, knock: 4, thud: 3, wood: 3, metal: 16, glass: 12, crash: 13, paper: 6, coins: 6, click: 1, drawer: 6, switch: 1, voice: 7, shout: 5, whistle: 7, bell: 51, alarm: 40,
  splash: 9, engine: 56, pop: 2, whoosh: 4, beep: 1, buzz: 7, chime: 19, heartbeat: 4, phone: 22, tick: 1, horn: 6, bang: 9, bark: 5, howl: 31, whisper: 7,
}
/** Meters from where a character makes a sound out that loses some decibels on the way. */
const far = (level: number, less = 0): number => Math.max(Math.round(10 ** ((level - less - FAINT) / 20)), 0)

/** The same for someone who walks, where so many decibels are around. */
const through = (noise: number): number => Math.round(10 ** ((SOUNDS["steps"]! - Math.max(noise - COVERS, FAINT)) / 20) * 10) / 10

const heard = (level: number): string => `characters hear it up to ${far(level)} m away, or ${far(level, 25)} m through a wall`
const file = ({ seconds, level }: Recording): string => `${Math.round(seconds * 10) / 10} s, ${Math.round(level)} dB, ${heard(level)}`

/** Works in a game with assets/radio.ogg. */
const RADIO = `// kinds/radio.ts, with assets/radio.ogg
export default kind({
  model: { box: [0.3, 0.2, 0.1], color: "#7a4a2a" },
  state: { on: false },
  hint: ({ self }) => (self.on ? "Switch it off" : "Switch it on"),
  on: {
    use({ self }) {
      self.on = !self.on
      self.sound("switch")
      self.sound("radio", { on: self.on, loud: 0.3 })
    },
  },
})`

const LAMP = `export default kind({
  model: "ceiling_lamp",
  body: "thin",
  state: { on: false },
  pose: ({ self }) => ({ lit: self.on }),
})
// In kinds/switch.ts, with a lamp that the place calls office_lamp:
export default kind({
  model: "light_switch",
  body: "thin",
  hint: () => "Light",
  on: {
    use({ self, world }) {
      const lamp = world.thing("office_lamp")
      lamp.on = !lamp.on
      self.sound("switch")
    },
  },
})`

const LAND = `land: {
  size: 200, rough: 2, beyond: "hills",
  features: {
    hill: { is: "hill", at: [-50, -40], wide: 80, high: 14 },
    lake: { is: "lake", at: [30, -30], wide: 60, deep: 4 },
    yard: { is: "level", at: [0, 20], wide: 12 },
    trail: { is: "path", along: [[0, 80], [4, 40], [0, 27]] },
    fence: { is: "fence", along: [[-10, 14], [-10, 30]] },
  },
  plants: {
    grass: { grow: "grass" },
    wood: { grow: "spruce", in: "hill", every: 6 },
    birches: { grow: "birch", every: 12, groups: 0.6, away_from: { yard: 5 } },
    reeds: { grow: "reeds", in: "lake" },
  },
},
areas: { cabin: room("5x4 m", { door_to: "yard", windows: ["north"] }) },
start: "trail.start",`
const WALKS_IN = `on: {
  enter({ who, area, player }) {
    if (area === "lake" && who.is_player) player.hint("The water is cold.")
  },
},`
const DAY = `// In a place: a day takes ten minutes, and the sun is up from 6 to 18.
on: {
  tick({ world }) {
    const hour = (8 + world.time / 25) % 24
    world.look({ sun: { height: 50 * Math.sin((hour - 6) / 12 * Math.PI), heading: hour * 15 } })
  },
},`
const SHOOTING = `// game.ts
keys: { fire: "click" },

// kinds/blaster.ts
export default kind({ model: { box: [0.05, 0.16, 0.3], color: "#5a6672" }, body: "loose", carry: true, aim: { as: "pistol", muzzle: [0, 0.13, -0.15], grip: [0, 0.05, 0.09], rest: [0, 0.04, 0.09] }, most: 1 })

// kinds/drone.ts
export default kind({
  model: { box: [0.5, 0.2, 0.5] },
  most: 3,
  state: { health: 2 },
  events: {
    shot({ self, world }) {
      self.health -= 1
      if (self.health > 0) return
      for (let i = 0; i < 6; i++) world.spawn("shard", { at: self.at, speed: [world.random(-3, 3), world.random(1, 4), world.random(-3, 3)], seconds: 4 })
      self.remove()
    },
  },
})

// kinds/shard.ts
export default kind({ model: { box: [0.1, 0.02, 0.06] }, body: "loose", most: 30 })

// places/yard.ts
on: {
  start({ world, player }) {
    player.give(world.spawn("blaster", { at: player.at }))
    for (let i = 0; i < 3; i++) world.spawn("drone", { in: "yard" })
  },
  press({ key, player }) {
    if (key !== "fire") return
    const hit = player.shoot({ spread: 0.5 })
    player.sound("bang")
    if (hit?.what?.kind === "drone") hit.what.send("shot")
  },
},`
const RELOADS = `// game.ts: keys: { fire: "click", reload: "r" }, state: { left: 12 }. In places/NAME.ts:
press({ key, world, player }) {
  const s = world.state
  if (player.reloads) return
  if (key === "reload") { player.reload(); s.left = 12 }
  if (key === "fire" && s.left > 0) { player.shoot(); s.left -= 1 }
},`
const AIMS = `// kinds/guard.ts, whom the place gives something to aim with: guard_1: put("guard", { at: "gate", items: ["blaster"] })
export default character({
  figure: "Male_Adult_16",
  state: { next: 0 },
  on: {
    see({ self, who }) { if (who.is_player) self.aimAt(who) },
    lose({ self }) { self.aimAt(null) },
    tick({ self, world }) {
      if (!self.on_target || world.time < self.next) return
      self.next = world.time + 1.5
      if (self.shoot({ spread: 2 })?.what?.is_player) world.lose()
    },
  },
})`
const WORN = `// kinds/headlamp.ts
export default kind({
  model: { box: [0.07, 0.05, 0.04], color: "#30343a" },
  worn: "forehead",
  hold: { grip: "around", thumb: "left" },
  state: { on: true },
  pose: ({ self }) => ({ lit: self.on }),
})
// kinds/backpack.ts
export default kind({ model: { box: [0.3, 0.42, 0.18], color: "#4a5d3a" }, body: "loose", weight: 3, worn: "back", hold: { grip: "handle", at: [0, 0.4, 0], thumb: "left" }, most: 4 })
// kinds/torch.ts, which stays on in the left hand while the right one takes other things
export default kind({ model: "flashlight", worn: "left_hand" })
// kinds/guard.ts, in a character
start({ self, world }) { self.give(world.spawn("backpack", { at: self.at })) },`
const TORCH = `// kinds/torch.ts. The flashlight of the library shines straight ahead of whoever holds it.
export default kind({
  model: "flashlight",
  body: "loose",
  carry: true,
  state: { on: true },
  pose: ({ self }) => ({ lit: self.on }),
})
// In game.ts: keys: { torch: "f" }. In places/NAME.ts, with a thing torch: put("torch", { at: "hall.south" }):
  look: { from: "night", adapts: 0 },
  on: {
    start({ player }) { player.give("torch") },
    press({ world, key }) { if (key === "torch") { const t = world.thing("torch"); t.on = !t.on } },
  },`

const FLOORS = `areas: {
  hall: room("6x5 m", { height: 3 }),
  // Another place for the floor above, with a door or stairs that lead there: world.goTo("upstairs", { at: "landing.door" })
}`

const BUILDING = `export default place({
  base: "honore",
  without: ["square.kiosk", "square.bollards"],
  areas: {
    shop: room("8x6 m", {
      at: [-24, 1], height: 3,
      door_to: { to: "square", side: "east" },
      windows: [{ side: "east", wide: 3.4, high: 2, low: 0.45 }, "south"],
      walls: "#e6dcc6", outside: "brick", floor: "tiles", roof: "hip",
    }),
    kitchen: room("4x5 m", { west_of: "shop", door_to: { to: "shop", wide: 1.6, high: 2.3 }, height: 3, outside: "brick", roof: "hip" }),
  },
  things: {
    desk: put("desk", { in: "shop", against: "north" }),
    fridge: put("fridge", { in: "kitchen", corner: "south_west" }),
    door: put("oak_door", { fills: "shop.door" }),
  },
  start: { at: "far_sidewalk.middle", facing: "shop" },
})`

/** What of a scene can be taken away: for each area how many there are of a kind. */
function standsIn(scene: string, scenes: Readonly<Record<string, Scene>>): object {
  const all = standingIn(scene, scenes)
  if (!all.length) return {}
  const areas: Record<string, string> = {}
  for (const a of new Set(all.map(s => s.area))) areas[a] = [...new Set(all.filter(s => s.area === a).map(s => s.group))].map(g => { const of = all.filter(s => s.group === g); return of.length === 1 ? of[0]!.kind : `${g.slice(a.length + 1)} (${of.length})` }).join(", ")
  return { without: { about: "What a place can take away. `without: [\"square.trees\"]` takes all of them, and `without: [\"square.tree_2\"]` one. What stands in none of its areas is `elsewhere.trees`. ichor plan square draws where each one stands.", areas } }
}

/** The spots that every area has. */
const SAVES = `export default rule({
  every: 0.5,
  run({ world, player }) {
    if (!world.state.checkpoint && player.in("cellar")) {
      world.state.checkpoint = true
      world.save()
    }
  },
})`

const BAR = `// ui/hearts.tsx
export default screen({
  view: ({ world }) => (
    <box style={{ position: "absolute", left: 24, bottom: 24, width: 200, height: 10, backgroundColor: "#00000080" }}>
      <box style={{ width: world.state.health * 2, height: "100%", backgroundColor: "#d04030", transition: 0.3, enter: { opacity: 0 }, leave: { opacity: 0 } }} />
    </box>
  ),
})`

const TEXTS = `// texts/en.ts
export default texts({ begin: "Begin", found: (count: number) => \`\${count} of 3 found\` })
// texts/fr.ts
export default translation({ begin: "Commencer", found: count => \`\${count} sur 3\` })
// in a screen
<text>{world.texts.found(2)}</text>`

const CLOTH = `// kinds/shawl.ts
export default kind({
  model: { cloth: [1.4, 1.4], fabric: "silk", color: "#8a2f3c" },
  state: { color: "#8a2f3c" as Color },
  pose: ({ self }) => ({ color: self.color }),
})`
const PINCH = `// game.ts: keys: { pinch: "click" }, player: { view: "angle", figure: "none" }. In places/NAME.ts:
on: {
  press({ world, key }) { if (key === "pinch") world.grip("fingers", { by: "pointer" }) },
  release({ world, key }) { if (key === "pinch") world.release("fingers") },
},
// It hangs from the pointer at the point that this was at, and the wheel brings it nearer.`

const EVERY = ["middle", "north", "east", "south", "west"]

export function topic(word: string, library: Library, scenes: Readonly<Record<string, Scene>>): object | null {
  const w = word.trim().toLowerCase()
  if (/^(areas?|spots?|surfaces?|zones?)$/.test(w)) return {
    ok: true,
    area: "A part of a place with a name: a room or a zone from its `areas`, or an area of its base. Rules ask for it with world.isIn(who, \"office\") and who.area.",
    spot: `A point with a name. Each area has ${EVERY.join(", ")}, as in "office.middle", and a room with a door has "office.door", or "office.door_to_hall" where it has several. A zone can name more of them.`,
    surface: "The top of a counter or a table of the base, such as \"bar.counter\". What a place puts itself needs none: { on: \"desk\" } takes the thing by its name.",
    example: `areas: {
  hall: room("6x5 m", { windows: ["north"] }),
  office: room("4x3 m", { east_of: "hall", door_to: "hall" }),
  trap: zone([-1, 0], [1, 1.5], { edge: [0, 1.4] }),
},
things: { desk: put("desk", { in: "office", against: "east" }), lamp: put("desk_lamp", { on: "desk" }), guard: put("guard", { at: "office.door" }) },`,
    of_the_bases: `ichor help ${Object.keys(scenes).join(" and ichor help ")} list those of the base scenes, ichor help room tells what a room can have, and ichor plan draws all of them`,
  }
  if (/^(scenes?|bases?)$/.test(w)) return {
    ok: true, about: "Scenes to build a place on, for its `base`. Each has areas with names and surfaces to put things on. Rooms and zones of the place add areas of its own.",
    scenes: Object.fromEntries(Object.entries(scenes).map(([n, s]) => [n, s.about])), more: `ichor help ${Object.keys(scenes)[0]} lists the areas, spots and surfaces of that scene`,
    without: "A place without `base` is open ground: ichor help land.",
  }
  const scene = scenes[w]
  if (scene) return {
    ok: true, scene: w, about: scene.about, start: scene.start,
    areas: Object.fromEntries(Object.entries(scene.areas).map(([n, a]) => [n, Object.keys(a.spots ?? {}).filter(s => !EVERY.includes(s)).join(" ")])),
    spots: `Each area also has ${EVERY.join(", ")}, as in "${Object.keys(scene.areas)[0]}.middle".`, surfaces: Object.keys(scene.surfaces ?? {}).join(" "),
    ...standsIn(w, scenes),
    houses: "A room can stand by itself on the street, a sidewalk or a square: ichor help buildings", example: `base: "${w}"`,
  }
  if (/^(buildings?|houses?|shops?|stores?|huts?|cabins?|walls?|roofs?|windows?|doors?|doorways?|openings?|facades?|fronts?|streets?|squares?)$/.test(w)) return {
    ok: true,
    about: "A house is one or more rooms. A room by itself stands with its middle `at` a point of open ground, or of a street, a sidewalk or a square of a base, and `turn` turns it by degrees. Others stand beside it with north_of, east_of, south_of and west_of, and are turned as it is. Lamp posts, trees and the like that are in the way of a room go by themselves. All rooms are on the ground floor.",
    example: BUILDING,
    outside: '`outside` is what the outer walls are of, by a material or a color. `roof: "flat"`, "gable" or "hip", or `{ is: "gable", of: "#7a3b2a", pitch: 40, eaves: 0.4 }`. Without them a room is a plain box, painted as inside.',
    windows: '`windows: ["south"]` puts usual ones along that wall, and `{ side: "south", wide: 4, high: 2.2, low: 0.4 }` is the front of a shop. `shift` moves it along the wall, to the east or south.',
    doorways: '`door_to: "square"` is an open doorway of 0.9 x 2.1 m, and a door is a thing that fills it. `{ to: "hall", side: "east", shift: 1, wide: 2.5, high: 2.4 }` tells more, and a wide one makes one large room of two.',
    in_the_way: '`without: ["bar.tables", "square.lamp_post_2"]` takes away what the base has there. ichor help honore lists what can go, and ichor plan square draws it with the names.',
    as_a_model: "A tent, a car or a house that is one model of parts works too: what is put at a point, and the start, can be between its parts. Things that lie flat with body: \"thin\" can be below others.",
    more: "ichor help room has all options, ichor help stairs tells about more floors, and ichor help land about hills and yards. games/corner_shop is a game with the shop above.",
  }
  if (/^(land|ground|nature|outdoors?|terrain|hills?|valleys?|cliffs?|paths?|roads?|fences?|features?)$/.test(w)) return {
    ok: true, about: "A place without `base` stands on open ground. `land` gives it a shape: features by name, each of which is an area with spots, and plants by rules. Without `land` it is 60 x 60 m of level grass with trees around it.",
    features: Object.fromEntries(Object.entries(FEATURES).map(([n, f]) => [n, `{ is: "${n}", ${f.needs} }`])),
    where: "x is meters to the east and z to the south of the middle. Heights come from the features: later ones lie on those before them. For a shape of your own give height: (x, z) => meters.",
    spots: "lake.north, hill.middle, trail.start and so on. A lake's north, east, south and west are on dry ground at its shore.",
    rooms: "A new room stands on a level feature: room(..., { door_to: \"yard\" }), or at a point where the ground is level: ichor help buildings.", example: LAND, more: "ichor help plants, ichor help water, ichor help day",
  }
  if (/^(plants?|trees?|grass|forests?|woods?|flowers?|rocks?|bush(es)?|reeds?)$/.test(w)) return {
    ok: true, about: "Rules in `plants` of a land, by any name. They keep away from water, ways, rooms and the start by themselves, and lean in the `wind` of the look. Trunks and rocks are solid, and the rest can be walked through.",
    grow: "grass, tall_grass, flowers, clover, fern, reeds, bush, oak, birch, pine, spruce, rocks, boulders, stones",
    how: "every: meters between two of them. size: [least, most] beside their usual size. in: the features that they grow in. from and to: two corners. away_from: { yard: 4 }. groups: from 0 to 1.",
    example: 'plants: { grass: { grow: "grass" }, wood: { grow: "pine", in: "hill", every: 8, size: [0.7, 1.2] }, poppies: { grow: "flowers", groups: 0.8, color: "#c02818" } }',
  }
  if (/^(water|lakes?|rivers?|seas?|ocean|beach|shore)$/.test(w)) return {
    ok: true, about: "Features of a land with water: lake, river and sea. Each is an area that someone is in while their feet are in its water, and its spots are on dry ground at the shore. Wind makes waves, and whoever walks in it makes rings.",
    lake: `{ is: "lake", ${FEATURES["lake"]!.needs} }`, river: `{ is: "river", ${FEATURES["river"]!.needs} }`, sea: `{ is: "sea", ${FEATURES["sea"]!.needs} }`,
    island: 'beyond: "sea" puts the whole land into the sea, whose water is at a height of -1.',
    example: WALKS_IN, more: "ichor help swim",
  }
  if (/^(outside|outside_loud|ambien(t|ce)|background( sounds?)?|weather|rain|wind|birds?|crickets?|traffic|noise|quiet|silence)$/.test(w)) return {
    ok: true, about: "What one hears of the outside comes from the place itself and from its look: nothing has to be started, and it changes softly when a rule changes the look.",
    by_itself: "A base in a town has far traffic, cars and sparrows. Open ground has birds in its trees by day (most of them around sunrise, few in rain and snow), crickets and an owl at night, wind in its leaves, needles and grass, and its lakes, rivers and sea from where they are.",
    weather: "`rain` and `wind` of the look are heard as strong as they are: rain on the ground and on leaves outside, on the roof and on the windows inside. A room gets what comes in through its windows and doors.",
    outside: 'look: { from: "night", outside: "forest" } lets a place sound like a "town", the "country", a "forest" or the "sea", and "none" is silence, also without rain and wind. outside_loud: 0.5 is 6 dB quieter. world.look({ outside: "none" }) in a rule changes it.',
    characters: `Loud rain, wind and water, and sounds of a game that go on, cover what is quieter. Someone who walks is heard from ${far(SOUNDS["steps"]!)} m away on a quiet evening, from ${through(47)} m in rain: 0.5, from ${through(53)} m in rain: 0.7, and from ${through(58)} m in rain: 1. What is more than ${COVERS} dB quieter than all that is not heard at all. In a room below the roof rain is about 8 dB quieter than outside, and a storey deeper it is as quiet as an evening.`,
    levels: "Decibels: a quiet evening 26 to 37, rain: 0.5 47, rain: 1 58, the shore of a sea 59 and of a river 46, wind: 20 in a forest 55.",
    example: 'look: { from: "night", rain: 0.6, wet: 1, clouds: 1, outside: "forest" },',
    walls: "The `outside` of a room is what its outer walls are of: ichor help buildings",
    more: "ichor help sounds, ichor help Look, and `ichor do listen seconds=5` names all that one hears",
  }
  if (/^(time_?outs?|slow_?tests?|time_?limits?|hangs?)$/.test(w)) return {
    timeout: "Each test has 20 seconds. A test that takes longer fails, with the step and the second of the game that it got to. `timeout: 60` in the file of a test gives it more, up to 120.",
    what_counts: "Only the time that the computer works on this test, so other programs don't make it fail. Twenty seconds are about ten minutes in the game.",
    what_to_do: "Begin nearer to what the test checks: player.put(\"office\"), world.thing(\"safe\").open = true or world.state.fuses = 3 at its start. One test plays the whole way to the goal, and the others check one rule each.",
    see_also: "`seconds` in the answer of `ichor try` names the tests that take longest. `within` in a test is about seconds in the game.",
    example: 'export default test({ place: "office", timeout: 60, play({ bot }) { bot.goTo("hall") } })',
  }
  if (/^(day|time of day|daytime|morning|evening|sunset|sunrise|fog)$/.test(w)) return {
    ok: true, about: "The time of day and the weather are parts of the look, which a rule can change in each tick. Fog is thickest in low places: fog: 0.004 fills a valley, and hills stand out of it.",
    example: DAY,
  }
  if (/^(cloths?|fabrics?|textiles?|curtains?|flags?|towels?|blankets?|tablecloths?|drapes?|sheets?|grips?|pinch|zips?|buttoned|fasten(ings?|s|ed)?)$/.test(w)) return {
    ok: true,
    about: "A kind whose model is { cloth: [wide, long], fabric, color } is a piece of real cloth. It falls, folds, slides, gets caught on corners and hooks, and colors the light that goes through it. What is solid in the place holds it up by itself: walls, things, and people as they move.",
    kind: CLOTH,
    put: 'put("shawl", { on: "lamp" }) lays it over a thing, and { at: [0, 2, 0] } lets it fall from there. shawl.put(...) in a rule does so again, flat and with nothing that holds it but what it `hangs` by.',
    hang: 'hangs: "top" in the model lets it begin upright and held there. self.release("top") takes it down.',
    grips: "Any number of grips at once, each with a name: self.grip(\"left\", { at: \"top_left\", by: player, bone: \"left_hand\" }), and self.release(\"left\"). A grip takes hold once what holds is within 3 cm of the cloth there, and never pulls it over: self.grips[\"left\"] has whether it holds and how many meters are missing. `ichor help Grip` tells about strength and shift.",
    with_the_mouse: PINCH,
    look: 'pose: ({ self }) => ({ fabric: self.fabric, color: self.color }) changes it while it runs, with fabrics: ["wool", "denim"] in the model for those that it can become. `ichor help Fabric` lists the fabrics.',
    fastenings: 'fastens: { zip: ["left", "right"], button: [[0.1, 0.9], [0.9, 0.9]] } in the model, and fastened: { zip: self.zip, button: true } in the pose, with self.zip from 0 to 1. Each closes only where its two halves are within 3 cm of each other, and self.closed has how much of it is.',
    ask: "self.at is its middle as it lies now, self.rests whether it lies still, and world.pointer.over and world.ray meet it where it is. All of that comes from the picture, a few frames late.",
    facts: "It weighs what its fabric weighs, sounds like that, and is held by grips, so a kind of cloth says no `weight`, `made_of` or `hold`.",
    garments: "A jacket on a chair is a kind whose model is { garment: \"jacket\", figure: \"NAME\" }, and people can put it on: ichor help clothes",
    in_a_test: "Without a picture a cloth stays flat where it was put. Rules, grips and their names work as always, and so do lines to it.",
  }
  if (/^(sounds?|loops?|audio|music|recordings?|wav|ogg|mp3)$/.test(w)) return {
    ok: true,
    about: "The names for self.sound(NAME), world.sound(NAME, at) and `sound.name` in a hear rule. The engine makes the sounds of feet, and of loose things that strike something.",
    steps: `Feet are heard up to ${far(SOUNDS["steps"]!)} m away from someone who walks, ${far(SOUNDS["steps"]!, -9.5)} m from someone who runs, and hardly at all from someone who sneaks. A character with hearing: 2 hears everything from twice as far. In a \`hear\` rule they are sound.name === "steps" with sound.by.`,
    sounds: Object.fromEntries(Object.entries(SOUNDS).map(([n, level]) => [n, `${(LASTS[n] ?? 0) / 10} s, ${heard(level)}`])),
    files: library.sounds.length ? Object.fromEntries(library.sounds.map(r => [r.name, r.why ? `${r.file} can't be played: ${r.why}` : file(r)])) : "none yet",
    your_own: "assets/creak.wav, assets/creak.ogg (Vorbis) or assets/creak.mp3 is the sound \"creak\". A meter away it is as loud as the file itself, so a file with little in it is quiet. After you add one, `files` here tells its decibels and how far it is heard. A voice has 60, a door 56 and a bell 78, and loud: 0.1 makes it 20 dB quieter.",
    music: 'music: "theme" in a place plays assets/theme.ogg for the player alone, and world.music("chase", { loud: 0.7, seconds: 1 }) changes it. It goes on when the next place asks for the same.',
    covered: "Rain, wind, water and sounds that go on cover quieter ones: see `ichor help outside`.",
    how: "loud: 2 doubles the distance and loud: 0.5 halves it. only_player: true is for what only the player hears, such as a heartbeat.",
    goes_on: 'self.sound("radio", { on: true }) goes on as a loop that moves with the thing, and { on: false } ends it. world.sound("rain", "hall.middle", { on: true }) stays there. A file begins again right at its end, so let its end fit its beginning.',
    example: RADIO,
  }
  if (/^(beams?|flash_?lights?|torch(es)?|spot_?lights?|head_?lights?|search_?lights?|cones?)$/.test(w)) return {
    ok: true,
    about: "A part of a model whose material has `glow` and `beam` shines one way, in a cone so many degrees wide: 25 for a flashlight, 40 for a headlight, 60 for a lamp over a stage. `lens` says out of which of its sides, before it is turned, so a cylinder with `lens: \"top\"` shines along its height. The library's flashlight has one.",
    a_flashlight: "In someone's hand it points where they look. With worn: \"left_hand\" instead of carry: true it stays there when they take something else:", example: TORCH,
    a_part: 'model({ size: [0.2, 0.2, 0.12], parts: [{ cylinder: [0.09, 0.01], at: [0, 0.1, -0.055], turn: [0, 90, 0], lens: "bottom", material: { color: "#fff1d6", glow: 200000, beam: 40 } }] })',
    dark: "`adapts: 0` in the look of the place keeps the camera from getting used to the dark, so that what the beam does not reach stays dark.",
  }
  if (/^(stairs?|steps_up|floors|storeys?|stories|upstairs|downstairs|cellars?|attics?)$/.test(w)) return {
    ok: true,
    about: "All rooms of a place are on one floor. Each floor of a house is a place of its own, and a door or stairs take the player there with world.goTo. What they carry and world.state come along.", example: FLOORS,
  }
  if (/^(effects?|particles?|sparks?|embers?|splinters?|chips?|shards?|drops?|dust|smoke|steam|fires?|flames?)$/.test(w)) return effectsHelp()
  if (/^(keys?|keyboard|controls?|mouse|buttons?|input|wasd)$/.test(w)) return {
    ok: true, about: "What the keys do for a player at the window. A game that explains its keys should name these.",
    keys: { "w a s d": "walk", mouse: "look around", shift: "run while it is down", ctrl: "sneak while it is down", space: "jump", "e or a click": "use what is in front, take what can be carried", q: "throw what is in the hand", esc: "the pause screen: save, load, settings, restart, quit", m: "marks the moment for the agent that makes the game" },
    screens: "While a screen with a button shows, the mouse is free and a click presses the button.",
    own: "Keys of the game's own have names in game.ts, and its places and screens get them by these names:", example: `export default game({ title: "Dark", first: "home", keys: { torch: "f" } })
// places/home.ts
on: { press({ world, key }) { if (key === "torch") { const t = world.thing("torch"); t.on = !t.on } } }`,
    try_them: "ichor do press w shift seconds=1 holds keys down in the game that runs, and bot.press(\"f\") does in a test.",
    gamepad: "Every game can be played with a gamepad too: ichor help gamepad",
    others_can_change_them: "The player gives keys other places in the settings, so a text names world.settings.keys.use.",
    on_a_screen: "ichor help slider: sliders, switches, inputs and things to drag",
  }
  if (/^(game_?pads?|joypads?|joysticks?|controllers?|sticks?|triggers?|rumble|vibration|xbox|playstation)$/.test(w)) return {
    ok: true, about: "Every game can be played with a gamepad, and needs nothing for that. It can be plugged in and out while the game runs.",
    buttons: {
      "left stick": "walk, as fast as the stick is out", "right stick": "look around", left_stick: "pressed down: run until the stick is let go", pad_b: "sneak, until it is pressed again", pad_a: "jump", pad_x: "use what is in front, take what can be carried", right_bumper: "throw what is in the hand", pad_menu: "the pause screen",
    },
    screens: "On a screen with buttons the left stick and the arrows move the focus, pad_a presses, and pad_b goes back in the pause screen. ichor help button has `focused`, the style of the button that has the focus.",
    other_views: "In a view from outside the left stick goes by the camera. Where the mouse is a pointer over the world, the right stick moves it, the right trigger clicks, and the arrows up and down zoom. Without a figure pad_a clicks too.",
    cutscenes_and_dialogues: "pad_a skips a cutscene and goes on in a dialogue. The left stick or the arrows go to a choice, and pad_a takes it.",
    own_keys: 'Each of the game\'s own keys gets a button by itself: "click" the right trigger, "right_click" the left one, "middle_click" the right stick pressed down, "space", "e", "q" and "ctrl" the button that jumps, uses, throws and sneaks. All others get, in the order of game.ts, pad_y, left_bumper, pad_right, pad_left, pad_up, pad_down, right_stick and pad_view. A list says which one it is:',
    example: 'keys: { fire: "click", reload: ["r", "pad_x"] }',
    hints: "A text names world.settings.keys.use, which is \"e\" or \"X\", or \"Cross\" on the gamepad of a PlayStation, whichever the player used last. world.settings.keys.walk is \"W A S D\" or \"left stick\".",
    aiming: "The view turns slower while the left trigger is down, and while someone or something with events that the player aims at is in the middle of it.",
    driving: "A car goes by the left stick, and pad_a is its hand brake: ichor help drive. player.stick has the left stick, or W A S D, as numbers for something of your own that the player steers, and player.amount(\"gas\") how far a trigger is down, with keys: { gas: [\"shift\", \"right_trigger\"] }.",
    rumble: "player.rumble(0.8, 0.3) shakes the gamepad. Shots and blasts do that by themselves.",
    the_player_chooses: "The settings have the speed of the stick, up and down swapped, the rumble, and the button of each action.",
    in_a_test: 'bot.stick("left", [0, 1], 2) walks for two seconds, bot.stick("right", [0.5, 0]) looks to the right, bot.press("right_trigger") fires, bot.press("right_trigger", 1, { pull: 0.5 }) holds it half down, and bot.press("pad_menu") pauses.',
    try_it: "ichor do press right_trigger seconds=0.2, and ichor do press stick=0,1 look_stick=0.5,0 seconds=1 with the two sticks",
  }
  if (/^(saves?|saving|saved|load|loading|checkpoints?)$/.test(w)) return {
    ok: true,
    about: "The player saves and loads with the pause screen, which every game has. A rule saves with world.save() at a checkpoint, and world.load() goes back to the last saved game. All state goes on as it was, and so do characters with their tasks, doors, loose things and kernels.",
    a_checkpoint: "The state says that it was saved, so that it happens once:", example: SAVES,
    slots: 'world.save("before_the_end") is another saved game beside "auto", and world.saves lists all of them, the last one first, with place, time, when, picture and broken.',
    older: "After a change of the game its saved games still load. State that is new gets its first value, and what is gone from the game is left out. When the place itself is gone, `broken` says so and the player reads it.",
    where: "out/saves of the game while it is made, out/saves_of_agents for ichor serve, and the folder of the player for a packaged game. Tests and bots keep theirs in memory: `world.save()` and `world.load()` work there too.",
    without: "menu: { save: false } in game.ts",
  }
  if (/^(settings?|options?|pause|pausing|menus?|escape|volume|full_?screen)$/.test(w)) return {
    ok: true,
    about: "Escape opens the pause screen: go on, save, load, settings, begin again and quit. It is there in every game and works with the mouse and with the keys. What the player sets is applied by the engine and kept for the next time.",
    read_and_write: "world.settings in rules and screens. `ichor help Settings` lists all of them.",
    custom: "Declare preferences in game.ts and change world.preferences in a screen. menu.preferences adds controls to the Game page. See ichor help SettingsMenu for key capture and Apply on a replacement screen.",
    example: "<text>{`${world.settings.keys.use} to open`}</text>",
    from_a_title_screen: 'world.openMenu("settings"), world.openMenu("load") and world.quit() for its buttons.',
    another_look: "A file ui/pause.tsx, ui/settings.tsx, ui/save.tsx or ui/load.tsx takes the place of that part. `ichor help MenuDef` has one.",
    without: "menu: { save: false, restart: false } in game.ts leaves out parts, and menu: false all of it.",
    in_a_test: 'bot.press("escape"), then bot.click("Settings")',
  }
  if (/^(texts?|languages?|translations?|words)$/.test(w)) return {
    ok: true,
    about: "The texts of a game in more than one language: texts/en.ts has all of them, and each other file has the same keys. ichor try names the file and the key that lacks one. The player picks the language in the settings, and the pause screen follows it.",
    example: TEXTS,
    in_a_kind: "label: ({ world }) => world.texts.key",
    names: "Files have the short name of the language: en, de, fr, es, it, pt, pl, ru, uk, el, ja, zh, zh_tw, ko.",
    large_alphabets: "For ja, zh, zh_tw and ko run `uv run tools/fonts.py GAME` in the engine's folder. It writes assets/fonts with the letters that the texts have, so run it again after a change of them.",
  }
  if (/^(skins?|skinning|themes|custom_ui|cursors?|scrollbars?)$/.test(w)) return {
    ok: true,
    about: "Pass theme in game.ts to draw controls across the game. Use skin on one widget for its own drawing, or skin={false} to opt out. ichor help Theme shows the available hooks.",
    input: "Slider fractionAt and choice indexAt map local pointer coordinates to values. Use <control> for custom gestures, wheel and key actions. See ichor help Control.",
    layout: "world.uiSize gives the available width, height and scale. Set uiScale in game.ts to choose the layout units.",
  }
  if (/^(widgets?|on_a_screen|sliders?|switch(es)?_on_a_screen|inputs?|inventory|inventories|drag|tooltips?|animations?|transitions?|fade)$/.test(w)) return {
    ok: true,
    about: "Elements for screens besides box, text, image and button. All of them work with the mouse and with the arrow keys and enter.",
    controls: "slider, switch, choice, tabs, input, grid and slot. `ichor help IntrinsicElements` has what each takes, and `ichor help Slot` an inventory with things to drag.",
    custom: "ichor help Theme shows how to draw the controls yourself. ichor help Control shows how to add a new one.",
    beside_them: "tip on any element is a text that shows while the mouse is on it. `cut` and `tint` in the style of an image show a part of it, or color it.",
    motion: "transition: 0.3 in a style moves each change of its size, place, color and opacity over so many seconds. enter is the style that it comes from, and leave the one that it goes to:", example: BAR,
    in_a_test: 'bot.set("name", 0.5) for a control with that name, and bot.drag("0", "3") from slot to slot',
  }
  if (/^figures?$/.test(w)) return {
    ok: true, about: "Figures for `figure:` of a character and of the player in game.ts.",
    figures: Object.fromEntries(library.figures.filter(f => !library.people[f]?.sits).map(f => [f, library.broken[f] ? `can't be used: ${library.broken[f]}` : library.about[f] || (library.animals[f] ? "an animal" : "its file does not say how it looks")])),
    only_for_sitting: library.figures.filter(f => library.people[f]?.sits).join(", ") || undefined,
    animals: Object.keys(library.animals).length ? "ichor help animals tells about these" : undefined,
    more: "ichor add character FILE game=FOLDER name=NAME makes one out of a model of a person, and with moves=animal out of one of an animal. ichor help bodies tells what the model needs",
  }
  if (/^(bod(y|ies)|body\.json|bones|skeletons?|vrm|fbx|figure\.json|t_?-?pose)$/.test(w)) return {
    fbx: "FBX models load directly. For a skinned human, put figure.json beside the file with the clip library, measurements, joint names and clothing contact surface. Run ichor check body NAME.fbx. To use clothing in the model as simulated garments, run ichor check clothes NAME.fbx and see ichor help patterns. See script/new/BODIES.md and the profile in games/wardrobe_alley.",
    ok: true, about: "What a model of a person needs for ichor add character and ichor check body. script/new/BODIES.md of the engine tells how to make one in Blender.",
    file: "A .glb, .gltf or .vrm in meters. The body stands upright on y = 0 and looks along +z in a T-pose: arms straight out to the sides, palms down, feet side by side and straight ahead. Each corner of its skin hangs on bones.",
    says_it: "NAME.body.json beside NAME.glb says what is what. ichor add character writes it with empty fields when it is missing, and tells for each of them what goes there. A VRM says its bones, its face, its source and its license itself.",
    needed_bones: "hips, spine, head, and with left and right before them UpperArm, LowerArm, Hand, UpperLeg, LowerLeg, Foot. They have the names of VRM 1.0, and so do the others that it can have, down to leftIndexDistal.",
    materials: BODY_WORDS,
    fabrics: "ichor help fabric lists them, such as denim, jersey, wool and leather. none is for what has no threads that one could see, such as a cape of plastic",
    threads: "How those of a fabric run: hang is up each piece as it stands, as in clothes, and flat is up in the picture. Where 1 in the texture coordinates is so many meters of cloth, bolt: [WIDE, HIGH] says it in place of threads, with the degrees that the warp is turned clockwise as a third number",
    labels: 'Where one material is several things, { labels: "what.png" } names a picture of flat colors on the same texture coordinates, and what.json beside it says what each color is: {"#ff0000": {"is": "cloth", "garment": "jacket", "fabric": "wool", "threads": "hang"}, "#00ff00": {"is": "skin"}}',
    follows: 'Skin and things that hang on no bone need one: "follows": {"scarf_end": "chest"}. null leaves a thing out that is no part of the body.',
    face: "Names of blend shapes for blinkLeft, blinkRight, aa (the mouth opens), mouthSmileLeft and mouthSmileRight, or null.",
    exact_names: "What the model says itself does not have to be in the file: bones with the names of VRM 1.0, shapes with those of VRM 1.0 or ARKit, and materials with is, fabric and threads in their extras.",
    license: 'One of the words in licenses/sources.json of the engine, such as CC0, CC BY 4.0 or "own work". What allows less than to pass it on in a game is "not to pass on".',
    movements: "For FBX use ichor add clip FILE.fbx figure=NAME name=ACTION. The installed figure gives the joint roles and reference pose. Without figure= put figure.json beside the animated file. Use rest=SECONDS for a reference pose in the take. A glTF file for ichor add clip says its bones in the same way, and needs nothing else of this. At rest the arms may hang lower than in a T-pose. `notes` in an answer lists what was left out of a file or taken for granted.",
    joints: "The joints of spine, chest, upperChest, neck and head go up in this order. A shoulder is farther in than its arm by at least 5% of the way between both arms, or it is null. One that lies 35 degrees or more off the way of a standard one is taken to be at rest there. A hand with fewer than two knuckles is turned as its forearm is.",
    example: BODY,
  }
  if (/^(aim|aiming|aims?_?at|reload(ing|s)?|rifles?|pistols?)$/.test(w)) return {
    ok: true, about: "Whoever has a thing with `aim` in its kind in their hand aims with it: the player at the middle of the picture, and a character from self.aimAt(who) until self.aimAt(null). Body, arms and hands do it by themselves, also while they walk and sneak.",
    a_character: "self.on_target tells when it is up and points there:", example: AIMS,
    how: 'aim: { as: "rifle", muzzle: [0, 0.16, -0.4], grip: [0, 0.08, 0.15], rest: [0, 0.1, -0.12] } has all four parts: whether it is held as a "rifle" or as a "pistol", where shots leave it, and where the right and the left hand have it, in meters of its model, whose front is at -z.',
    help_to_aim: "target: true in a kind slows down the view of a gamepad while the player aims at it, as for characters.",
    shots: "shoot() and launch() go along its barrel, and hands, shoulders and view kick by themselves. `ichor help shooting` tells what they hit.",
    reload: "player.reload() and self.reload() show how it is filled, and how much is left is up to your rules:", reload_example: RELOADS,
    left_hand: 'With something `worn: "left_hand"`, such as a flashlight, the right hand aims alone.', game: "games/paint_yard is a whole game of this",
  }
  if (/^(hands?|arms?|carry(ing)?|hold(ing)?|held|first.?person|body)$/.test(w)) return {
    ok: true, about: "`carry` in a kind lets `use` put it into the hands of the player, and pickUp into those of a character. The last one of player.items that is not worn is in the hands, and the others are in the pockets.",
    hold: "`hold` says how: grip \"around\" for a bottle, \"flat\" for a book or a key, with palm: \"bottom\" for the side that lies on the palm, \"level\" for a plate, \"handle\" for a suitcase, \"two_hands\" for a crate, \"ahead\" for what has its front where they look, with thumb: \"front\" for a flashlight that the fingers go around and thumb: \"top\" for a drill with a grip below it, and \"blade\" for a sword. The models of the library have it, and one of your own gets it in its file or in the kind. `ichor help Hold` has all parts.",
    drink: "`rim` is how wide the opening is that they drink from, for player.act(\"drink\") with a cup or a bottle in the hand.",
    eyes: 'With a `figure` for the player in game.ts and view: "eyes", the player has their own arms, hands and body before them: what they carry, aim, throw, use and drink. Without a figure only the thing is to be seen.',
    example: `export default game({ title: "Bakery", first: "shop", player: { view: "eyes", figure: "Chef_Female_01" } })
// kinds/tray.ts
export default kind({ model: { box: [0.5, 0.04, 0.35], color: "#9aa0a6" }, body: "loose", carry: true, hold: { grip: "two_hands", at: [0, 0.02, 0] } })`,
    movements: 'player.act("drink") and the others of `ichor help gestures` move the arms, too',
    aim: "ichor help aiming", worn: "ichor help worn",
  }
  if (/^(patterns?|sewing|tailors?|seams?|garment_files?)$/.test(w)) return patternHelp()
  if (/^(clothes|clothing|garments?|outfits?|wear(s|ing)?|dress(ed|ing)?|shirts?|trousers|jackets?)$/.test(w)) return clothesHelp(library)
  if (/^(worn|hats?|helmets?|masks?|glasses|backpacks?|rucksacks?|holsters?|belts?|headlamps?|equip(ment)?)$/.test(w)) return {
    ok: true, clothes: "ichor help clothes tells about shirts, trousers and all else that is cloth", about: '`worn` in a kind is where on someone it is: around the "head" for a hat, at the "forehead" for a headlamp, "face" for a mask, "eyes" for glasses, "back", "belt" or "left_hand". It is among their `items` as any other thing, and shows there and shines while their hands do something else.', example: WORN,
    on_and_off: "The use key and pickUp put it on, and so does give. drop takes it off.",
    hold: "Whoever takes it, puts it down or gives it away has it in the hand for a moment, so it needs a `hold` as all else that is carried: `ichor help hands`.",
    fits: 'It fits figures of all sizes. Its front looks ahead, and on the back to the back. `worn: { on: "back", long: true }` is for a rifle or a sword, which goes across the back, or hangs from the belt. `worn: { on: "head", shift: [0, 0.02, 0] }` moves it.',
    own_eyes: "The player does not see what is on their own head, but its light, its shadow and it in a mirror.",
  }
  if (/^(cameras?|views?|isometric|top.?down|platformers?|third.?person|pointer|mouse|clicks?|strategy)$/.test(w)) return {
    ok: true,
    about: "player.view in game.ts, or `view` of a place, says where the camera is, and world.camera changes it while the game runs. `ichor help View`, `ichor help PlayerDef` and `ichor help Camera` have all parts.",
    views: { eyes: "out of the player's eyes", behind: "over the shoulder", above: "from above", angle: "from above over the corner of the rooms, as isometric games have it", side: "from the side, for platformers", fixed: "cameras of the place, one for each area" },
    from_above_and_at_an_angle: "Roofs and walls that hide the player are cut off, and their light and shadows stay. The mouse is a pointer: world.pointer tells what it is at, `click` rules of things, characters and the place tell of clicks, and click_to_walk sends the player there.",
    without_a_figure: 'player: { view: "above", figure: "none" } is for strategy and puzzle games. W A S D and the edges of the picture move the camera, the wheel zooms, Q and E turn it. player.at is what it looks at.',
    example: 'export default game({ title: "Heist", first: "museum", player: { view: "angle", figure: "Male_Adult_04", click_to_walk: true, camera_far: 24 } })',
    a_click: 'on: { click({ self, world }) { world.log(self.name) } }   // in a kind; in a place: click({ at, what }) { }',
    effects: "world.camera.zoom, .shake, .focus, .fade and .bars, and world.speed(0.3) for slow motion",
    in_a_test: 'bot.clickOn("safe"); bot.arrive()',
    see_also: "ichor help cutscene, ichor help dialogue",
  }
  if (/^(shooting|shooters?|guns?|weapons?|bullets?|arrows?|projectiles?|spawning|explosions?)$/.test(w)) return {
    ok: true, about: "Rules bring new things and characters into the world with world.spawn, and take them out with remove(). Someone whose hand has a thing with `aim` in its kind points it at what they aim at, and can shoot.", example: SHOOTING,
    at_once: "player.shoot() and self.shoot() of a character tell what the line met at once. A character first needs self.aimAt(who), and self.on_target tells when it is up.",
    in_flight: 'player.launch("arrow", 60) lets a new thing go to where they aim. With body: "flying" in its kind it meets everything at any speed and stays where it hit, and its `hit` rule gets speed, at, normal, other and part. weight: 0 lets it fly straight. For what comes from elsewhere, spawn it with a `speed`.',
    marks: 'world.spawn("mark", { at: hit.at, up: hit.normal, seconds: 30 }) lays something flat on what was hit.',
    lines: "world.ray(self, player)?.what === player tells whether nothing is between them, and world.near(at, meters) who and what is around a point. world.blast(at, { meters, speed }) pushes loose things and lets characters fall, but for those behind a wall.",
    held_down: 'player.isDown("fire") in a tick rule is for what goes on while the key is down, and on.release tells for how long it was.',
    most: "Each kind that rules spawn or launch says with `most` how many of it there can be at a time, since their bodies and pictures are made when the place is loaded. A new one takes the place of the oldest that flies or has `seconds`. What a character of the place comes with needs no `most`.",
    bots: 'bot.press("click", 0.1, { at: "drone_1" }) aims and shoots in a test.', game: "games/paint_yard is a whole game of this",
  }
  if (/^(stances?|crawl|ride|clips?|gestures?|fight|shoot)$/.test(w)) return {
    ok: true, about: "stance is how someone carries their whole body until stance(null), and act is what they do once. Both only show: what a shot or a punch does is up to your rules.",
    stances: Object.fromEntries(Object.entries(STANCES).map(([n, s]) => [n, s.about + (s.most ? `. Up to ${s.most} m/s` : "")])),
    gestures: Object.fromEntries(Object.entries(GESTURES).filter(([n]) => n !== "pull_up").map(([n, s]) => [n, `${s} s`])),
    of_this_game: Object.fromEntries([...readClips()].map(([n, c]) => [n, `${c.seconds} s${c.loops ? ", goes on again and again" : ""}${c.speed ? `, at ${c.speed} m/s` : ""}`])),
    more: 'ichor add clip FILE name=NAME imports an animation in a .fbx, .glb, .gltf or .vrm. For an FBX action give figure= to use the bone mapping and rest pose of an FBX in the game. For stance it needs way=: "arms" when only what is above the waist counts and the legs walk meanwhile, "low" for someone who keeps low, "walks" for feet on the ground that go on as far as they move, "along" and "up" when hands and feet are where the clip has them on the way, and "stays"',
    aiming: "ichor help aiming tells how someone points something at others",
    example: 'see({ self, who }) { self.stance("block", { at: who }) }, hit({ self }) { self.stance(null); self.act("hit") }',
  }
  if (/^(animals?|creatures?|birds?)$/.test(w) || w in library.animals) return animalTopic(library)
  if (/^(lamps?|lights?|lit|glow|switch(es)?|dark|darkness)$/.test(w)) return {
    ok: true,
    about: "Each room has a lamp of its own in its ceiling, and `light` in room(...) is how bright that makes the floor in lux, 0 for none. Things give light too when their model has a material with `glow`: lamps of the library do. With `lit: false` in its pose a thing gives none.",
    a_lamp_with_a_switch: "Give the room light: 0, put a lamp into it, and let its state tell `lit`:", example: LAMP,
    dark: "Characters see little in the dark. player.lit is the light on the player from 0 to 1, and world.light(at) tells lux at a point. A lamp that someone carries counts too.",
    outside: 'look: "night" in a place sets the sky, and `ichor help Look` has its parts. `adapts` there says how far the camera gets used to the dark.',
    one_way: "`ichor help beam` tells about flashlights and other lamps that shine one way.",
  }
  return machineHelp(w)
}

/** What a command does, when the word is one. */
export function commandHelp(word: string): object | null {
  const w = word.trim().toLowerCase().replace(/^ichor /, "")
  const c = Object.hasOwn(COMMANDS, w) ? COMMANDS[w]! : null
  return c && { command: `ichor ${w}`, about: c.about, ...(c.more ? { more: c.more } : {}), example: c.example }
}
