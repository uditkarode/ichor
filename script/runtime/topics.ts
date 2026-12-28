/** What `ichor help` says about words that are no names in ichor.d.ts: the commands, the sounds, the figures, and lamps. */
import type { Scene } from "./areas.js"
import type { Library } from "./library.js"
import { LOOKS, SEATED } from "./figures.js"
import { FAINT, SOUNDS } from "./sounds.js"
import type { Recording } from "./recordings.js"

/** Each command in one line, with an example. `game=FOLDER` is the folder that the shell is in when it is left out. */
export const COMMANDS: Record<string, { about: string; more?: string; example: string }> = {
  new: { about: "Begins a game in a new folder: one room, one kind and one test", example: "ichor new games/lighthouse" },
  brief: { about: "The game on one screen: places, kinds, characters, tests, the last try, what is done, and what the human marked", example: "ichor brief game=games/cafe_night" },
  help: { about: "What there is to know about a word", example: "ichor help kind" },
  make: { about: "Finds a model or a material by a few words, or writes a box that holds its place", more: "It looks in the game, the library and Poly Haven. The answer has its name and its size. picture=FILE.png saves how it looks from all sides, and size=WxHxD, name=, kind=model|material and from=library|polyhaven|box narrow it down.", example: 'ichor make "old leather armchair" game=games/cafe_night picture=out/chair.png' },
  add: { about: "Makes a figure for the game out of a model of a person from a file", example: "ichor add character from=thief.glb game=games/cafe_night" },
  try: { about: "Checks the types, whether all things fit where they go, and plays all tests, in seconds and without a picture", more: "place=NAME looks at one place only, test=WORD at the tests with that in their name, and seed=N gives world.random other numbers. Each mistake has the line, the right names and an example. It is ok when `ok` is true and each place has its goal reached by a test.", example: "ichor try game=games/cafe_night" },
  run: { about: "Runs a piece of TypeScript at the first moment of a place, and tells what it returns", more: "The code can use world, player, bot and level, as in a test. Nothing that it changes stays. place=NAME is for another place than the first one, mark=N for the moment that the human marked, and replay=FILE runs a call of a kernel again.", example: "ichor run 'bot.take(\"key\"); return player.items' game=games/cafe_night" },
  bots: { about: "Lets many players play by themselves and tells where they got stuck, what failed, and what nobody ever used", more: "place=, runs=, seconds= and seed= can be told. Each finding has the replay that shows it.", example: "ichor bots game=games/cafe_night" },
  done: { about: "Tries the whole game, and when that is ok writes the sentence into journal.md, which brief tells", more: "mark=N takes a mark of the human off the list.", example: "ichor done 'The guard hears a glass that breaks' game=games/cafe_night" },
  play: { about: "Opens the game in a window for a human", more: "place=NAME begins in another place. Files that change are read again while it runs, and what goes on stays. The M key marks a moment, which brief lists then. Commands of `ichor do` work with it too.", example: "ichor play game=games/cafe_night" },
  serve: { about: "Runs the game without a window, for `ichor do`", more: "It takes some seconds to begin, prints a line when it is ready and runs until `ichor do quit`, so start it in the background. name=NAME lets several run side by side, and then each command is ichor do name=NAME .... size=1280x720 makes it faster. Files that change are read again while it runs.", example: "ichor serve game=games/cafe_night size=1280x720 name=mine" },
  do: { about: "Sends a command to the game that runs: look at it, press keys, take pictures", more: "In a game these are of use: game tells what goes on, shot out=FILE.png takes a picture, press w seconds=1 holds a key, put bar.middle puts the player somewhere, look right=30 turns the view, click \"Again\" presses a button, screens tells what the screens show, replay TEST pictures=6 strip=1 shows a test, strip of=guard count=8 shows a movement, mark, restart and quit. `ichor do help shot` tells more about one of them.", example: "ichor do shot out=out/now.png" },
  mcp: { about: "Offers all this as tools of the Model Context Protocol", example: "ichor mcp game=games/cafe_night" },
}

/** Tenths of a second that each sound lasts. */
const LASTS: Record<string, number> = {
  steps: 3, door: 8, lock: 4, knock: 4, thud: 3, wood: 3, metal: 16, glass: 12, crash: 13, paper: 6, coins: 6, click: 1, drawer: 6, switch: 1, voice: 7, shout: 5, whistle: 7, bell: 51, alarm: 40,
  splash: 9, engine: 56, pop: 2, whoosh: 4, beep: 1, buzz: 7, chime: 19, heartbeat: 4, phone: 22, tick: 1, horn: 6, bang: 9,
}
/** Meters from where a character makes a sound out that loses some decibels on the way. */
const far = (level: number, less = 0): number => Math.max(Math.round(10 ** ((level - less - FAINT) / 20)), 0)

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

/** The spots that every area has. */
const EVERY = ["middle", "north", "east", "south", "west"]

export function topic(word: string, library: Library, scenes: Readonly<Record<string, Scene>>): object | null {
  const w = word.trim().toLowerCase()
  if (/^(scenes?|bases?|areas?|spots?|surfaces?)$/.test(w)) return {
    ok: true, about: "Scenes to build a place on, for its `base`. Each has areas with names and surfaces to put things on. Rooms and zones of the place add areas of its own.",
    scenes: Object.fromEntries(Object.entries(scenes).map(([n, s]) => [n, s.about])), more: `ichor help ${Object.keys(scenes)[0]} lists the areas, spots and surfaces of that scene`,
    without: "A place without `base` is an open floor below the sky.",
  }
  const scene = scenes[w]
  if (scene) return {
    ok: true, scene: w, about: scene.about, start: scene.start,
    areas: Object.fromEntries(Object.entries(scene.areas).map(([n, a]) => [n, Object.keys(a.spots ?? {}).filter(s => !EVERY.includes(s)).join(" ")])),
    spots: `Each area also has ${EVERY.join(", ")}, as in "${Object.keys(scene.areas)[0]}.middle".`, surfaces: Object.keys(scene.surfaces ?? {}).join(" "),
    example: `base: "${w}"`,
  }
  if (/^(sounds?|loops?|audio|music|recordings?|wav|ogg|mp3)$/.test(w)) return {
    ok: true,
    about: "The names for self.sound(NAME), world.sound(NAME, at) and `sound.name` in a hear rule. The engine makes the sounds of feet, and of loose things that strike something.",
    sounds: Object.fromEntries(Object.entries(SOUNDS).map(([n, level]) => [n, `${(LASTS[n] ?? 0) / 10} s, ${heard(level)}`])),
    files: library.sounds.length ? Object.fromEntries(library.sounds.map(r => [r.name, r.why ? `${r.file} can't be played: ${r.why}` : file(r)])) : "none yet",
    your_own: "assets/creak.wav, assets/creak.ogg (Vorbis) or assets/creak.mp3 is the sound \"creak\". A meter away it is as loud as the file itself, so a file with little in it is quiet. After you add one, `files` here tells its decibels and how far it is heard. A voice has 60, a door 56 and a bell 78, and loud: 0.1 makes it 20 dB quieter.",
    music: 'music: "theme" in a place plays assets/theme.ogg for the player alone, and world.music("chase", { loud: 0.7, seconds: 1 }) changes it. It goes on when the next place asks for the same.',
    how: "loud: 2 doubles the distance and loud: 0.5 halves it. only_player: true is for what only the player hears, such as a heartbeat.",
    goes_on: 'self.sound("radio", { on: true }) goes on as a loop that moves with the thing, and { on: false } ends it. world.sound("rain", "hall.middle", { on: true }) stays there. A file begins again right at its end, so let its end fit its beginning.',
    example: RADIO,
  }
  if (/^figures?$/.test(w)) return {
    ok: true, about: "Figures for `figure:` of a character and of the player in game.ts.",
    figures: Object.fromEntries(library.figures.filter(f => !SEATED.includes(f)).map(f => [f, LOOKS[f] ?? "a figure of this game"])),
    only_for_sitting: library.figures.filter(f => SEATED.includes(f)).join(", ") || undefined,
    more: "ichor add character from=FILE makes one out of a model of a person",
  }
  if (/^(lamps?|lights?|lit|glow|switch(es)?|dark|darkness)$/.test(w)) return {
    ok: true,
    about: "Each room has a lamp of its own in its ceiling, and `light` in room(...) is how bright that makes the floor in lux, 0 for none. Things give light too when their model has a material with `glow`: lamps of the library do. With `lit: false` in its pose a thing gives none.",
    a_lamp_with_a_switch: "Give the room light: 0, put a lamp into it, and let its state tell `lit`:", example: LAMP,
    dark: "Characters see little in the dark. player.lit is the light on the player from 0 to 1, and world.light(at) tells lux at a point. A lamp that someone carries counts too.",
    outside: 'look: "night" in a place sets the sky, and `ichor help Look` has its parts.',
  }
  return null
}

/** What a command does, when the word is one. */
export function commandHelp(word: string): object | null {
  const w = word.trim().toLowerCase().replace(/^ichor /, "")
  const c = Object.hasOwn(COMMANDS, w) ? COMMANDS[w]! : null
  return c && { command: `ichor ${w}`, about: c.about, ...(c.more ? { more: c.more } : {}), example: c.example }
}
