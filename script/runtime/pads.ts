/**
 * What someone does with a gamepad in one tick. The engine tells which buttons are down and where the sticks are, and here that becomes
 * steps, looks, the game's own keys and choices on a screen. The sticks and the triggers also go to rules as numbers.
 */
import { isButton } from "./buttons.js"
import type { Button, Device, Make } from "./buttons.js"
import { hasOrbitInput, hasPointer, isBodiless, looksOn } from "./camera.js"
import type { Screens } from "./screens.js"
import { input, ownKeys, padButtons, setDevice } from "./devices.js"
import { aim, isOnTarget } from "./shots.js"
import { clamp, RADIANS } from "./vec.js"
import type { Input, World } from "./world.js"

/** A gamepad as the engine tells it. Without a field, that part of it is at rest. Sticks are to the right and up, from -1 to 1. */
export interface PadInput {
  make?: Make
  /** Buttons that went down since the last tick, and all that are down. */
  pressed?: readonly string[]
  down?: readonly string[]
  left?: readonly [number, number]
  right?: readonly [number, number]
  /** How far the two triggers are down, from 0 to 1. */
  pulls?: readonly [number, number]
}
export interface PadState {
  /** What the player used last. */
  by: Device
  /** Whether they sneak or run until the button is pressed again, or the stick is let go. */
  sneaks: boolean
  runs: boolean
  /** The way that the focus of a screen goes while the stick is held, and the seconds until it goes on. */
  way: Way | null
  wait: number
  /** The left stick, or the keys that walk, and how far each of the game's own keys is down on a trigger. */
  stick: [number, number]
  pulls: Record<string, number>
}
export const NO_PAD: Readonly<PadState> = { by: "keys", sneaks: false, runs: false, way: null, wait: 0, stick: [0, 0], pulls: {} }

type Way = "up" | "down" | "left" | "right"
const ARROWS: Readonly<Partial<Record<Button, Way>>> = { pad_up: "up", pad_down: "down", pad_left: "left", pad_right: "right" }

/** How far a stick goes before it counts, and where it counts as all the way. */
const REST = 0.16, FULL = 0.96
/** Radians a second that the view turns to the side and up with the stick all the way out. */
const ASIDE = 210 * RADIANS, UPWARDS = 120 * RADIANS
/** The part of that which is left while the left trigger is down, and while what the player aims at is in the middle of the view. */
const CAREFUL = 0.55, STICKY = 0.5
/** How far the pointer goes in a second, in heights of the picture, and what the arrows of the gamepad are on the wheel of a mouse in one second. */
const POINTS = 1.1, WHEELS = 80
/** Seconds that a stick is held before the focus goes on, and from then on for each step. */
const HELD = 0.4, AGAIN = 0.12

/** A stick without the part around its middle that counts as nothing. */
function moved(stick: readonly [number, number] | undefined): [number, number] {
  if (!stick) return [0, 0]
  const far = Math.hypot(...stick)
  if (far <= REST) return [0, 0]
  const much = clamp((far - REST) / (FULL - REST), 0, 1) / far
  return [stick[0] * much, stick[1] * much]
}
/** Small moves turn the view slowly, to aim with. */
const curved = ([x, y]: [number, number]): [number, number] => { const far = Math.hypot(x, y), much = 0.3 + 0.7 * far * far; return [x * much, y * much] }

const wayOf = ([x, y]: [number, number], down: readonly string[]): Way | null => {
  for (const b of down) { const way = isButton(b) ? ARROWS[b] : undefined; if (way) return way }
  return Math.hypot(x, y) < 0.5 ? null : Math.abs(x) > Math.abs(y) ? (x > 0 ? "right" : "left") : y > 0 ? "up" : "down"
}

/** Puts what the gamepad does into the input of this tick, and moves the focus of a screen that has the mouse. */
export function takePad(w: World, screens: Screens, i: Input): void {
  const s = w.s.pad, g = i.pad
  s.stick = [i.side, i.ahead]
  s.pulls = {}
  if (i.keyboard) { s.by = "keys"; s.sneaks = s.runs = false }
  const left = moved(g?.left), right = moved(g?.right), pressed = g?.pressed ?? [], down = g?.down ?? []
  if (g && (pressed.length || down.length || left[0] || left[1] || right[0] || right[1])) s.by = g.make ?? "xbox"
  setDevice(s.by)
  if (s.by === "keys") return

  if (pressed.includes("pad_menu")) i.escape = true
  // A bot goes by headings of its own, but with a stick it goes by the camera as a player does.
  if (g && !i.ahead && !i.side) i.by_yaw = false
  const plays = !w.s.screens.paused && w.s.stage === "play", { cutscene, talk } = w.s
  /** Whether the pointer is over the world, which the right stick moves then. */
  const over = plays && !talk && hasPointer(w)
  const modal = w.s.screens.modal !== null
  const free = modal || (screens.isFree(w) && !over && !(talk && !talk.chooses)), way = wayOf(left, down)
  const own = ownKeys(w.files), buttons = padButtons(), chooses = free && screens.hasButtons()
  /** Whether a screen has the button for itself, to choose with. The one of a game's own key is that key where the game has it on the space bar, as for "press space to begin". */
  const chosen = (name: string, b: Button): boolean => (free && b === "pad_b" && screens.handlesBack()) || (chooses && (ARROWS[b] !== undefined || (b === "pad_a" && (talk !== null || !own[name]!.includes("space")))))
  const begins = Object.keys(own).some(name => buttons[name] === "pad_a" && !chosen(name, "pad_a"))
  if (free) onScreen(w, screens, i, pressed.filter(b => b !== "pad_a" || modal || !begins), way)
  // A stick that is held while a screen opens has to come back first.
  else s.wait = HELD
  if (s.way !== way) s.wait = HELD
  s.way = way

  if (modal) return
  const pulls = g?.pulls ?? [0, 0]
  for (const name of Object.keys(own)) {
    const button = buttons[name]
    if (!button || chosen(name, button)) continue
    const pull = button === "left_trigger" ? pulls[0] : button === "right_trigger" ? pulls[1] : 0
    if (pull > 0.03) s.pulls[name] = pull
    if (pressed.includes(button) && !i.down.includes(name) && w.s.screens.modal === null) i.keys = [...i.keys, name]
    if (down.includes(button) && !i.down.includes(name)) i.down = [...i.down, name]
  }
  if (free || !plays) return

  const went = (action: string): boolean => { const b = buttons[action]; return b !== undefined && pressed.includes(b) }
  if (cutscene || talk) { i.skip ||= went("jump") || (talk !== null && went("use")); return }
  // In a view from the side, "up" on the keyboard jumps. A stick is seldom held level, and the gamepad has a button for that.
  if (w.s.camera.view.name === "side") left[1] = 0
  i.side = clamp(i.side + left[0], -1, 1)
  i.ahead = clamp(i.ahead + left[1], -1, 1)
  s.stick = [i.side, i.ahead]
  if (went("sneak")) { s.sneaks = !s.sneaks; s.runs = false }
  if (went("run")) { s.runs = !s.runs; s.sneaks = false }
  // The stick can be pressed before it goes out.
  if (Math.hypot(...left) < 0.3 && !down.includes(buttons["run"] ?? "")) s.runs = false
  if (went("jump")) { i.jump = true; s.sneaks = false }
  if (w.s.player.rides && down.includes(buttons["jump"] ?? "")) i.brake = true
  if (went("use")) i.use = true
  if (went("throw")) i.throw = true
  i.sneak ||= s.sneaks
  i.run ||= s.runs
  if (over) {
    const [width, height] = w.size, p = w.s.pointer, taken = Object.keys(own).map(name => buttons[name])
    const [x, y] = i.pointer ?? (p ? [p.x, p.y] : [width / 2, height / 2]), by = curved(right), much = POINTS * height * input.stick_speed * i.dt
    const click = (pressed.includes("right_trigger") && !Object.keys(own).some(name => buttons[name] === "right_trigger" && !own[name]!.includes("click"))) || (isBodiless(w) && pressed.includes("pad_a") && !taken.includes("pad_a"))
    if (by[0] || by[1] || click) {
      i.pointer = [clamp(x + by[0] * much, 0, width - 1), clamp(y - by[1] * much, 0, height - 1)]
      if (click) i.click = true
      if (screens.pointAt(w, i.pointer, click)) i.click = false
    }
    for (const [b, to] of [["pad_up", -1], ["pad_down", 1]] as const) if (down.includes(b) && !taken.includes(b)) i.wheel = (i.wheel ?? 0) + to * WHEELS * i.dt
  }
  if ((looksOn(w) && !hasOrbitInput(w)) || (!right[0] && !right[1])) return
  const [x, y] = curved(right), { stick_speed: speed, invert_stick } = input
  const slow = (down.includes("left_trigger") ? CAREFUL : 1) * (isTracked(w) ? STICKY : 1) * speed * i.dt
  i.yaw += x * ASIDE * slow
  i.pitch = clamp(i.pitch + (invert_stick ? -y : y) * UPWARDS * slow, -1.5, 1.5)
  i.looked = true
}

/** Whether the player holds something to aim with, and has someone or a target in the middle of the view. */
function isTracked(w: World): boolean {
  if (!isOnTarget(w, w.s.player)) return false
  const { hit } = aim(w, w.s.player)
  return !!hit?.person || (!!hit?.thing && w.kindOf(hit.thing).target === true)
}

/** Goes through a screen and presses what has the focus. */
function onScreen(w: World, screens: Screens, i: Input, pressed: readonly string[], way: Way | null): void {
  const s = w.s.pad, { modal } = w.s.screens
  if (input.capturing !== null) {
    const button = pressed.find(b => b !== "pad_menu")
    if (button) screens.answer(w, button)
    return
  }
  if (way) {
    if (way !== s.way || pressed.some(b => isButton(b) && ARROWS[b] === way)) screens.go(w, way)
    else if ((s.wait -= i.dt) <= 0) { screens.go(w, way); s.wait = AGAIN }
  }
  for (const b of pressed) {
    if (b === "pad_a") screens.go(w, "enter")
    else if (b === "pad_b" && (modal !== null || screens.handlesBack())) i.escape = true
    else if (b === "left_bumper" || b === "right_bumper") screens.turnPage(w, b === "left_bumper" ? -1 : 1)
  }
}
