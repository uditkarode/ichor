/** The buttons of gamepads: their names, what is printed on them, and which one each action has when nobody says. */

/** All buttons by their place. `pad_a` is the lower one of the four at the right thumb on every gamepad. */
export const BUTTONS = [
  "pad_a", "pad_b", "pad_x", "pad_y", "pad_up", "pad_down", "pad_left", "pad_right", "left_bumper", "right_bumper", "left_trigger", "right_trigger", "left_stick", "right_stick", "pad_menu", "pad_view",
] as const
export type Button = typeof BUTTONS[number]
export type Make = "xbox" | "playstation" | "nintendo"
/** What the player used last. */
export type Device = "keys" | Make

export const isButton = (key: string): key is Button => (BUTTONS as readonly string[]).includes(key)

const PRINTED: Readonly<Record<Make, readonly string[]>> = {
  xbox: ["A", "B", "X", "Y", "D-pad up", "D-pad down", "D-pad left", "D-pad right", "LB", "RB", "LT", "RT", "LS", "RS", "Menu", "View"],
  playstation: ["Cross", "Circle", "Square", "Triangle", "D-pad up", "D-pad down", "D-pad left", "D-pad right", "L1", "R1", "L2", "R2", "L3", "R3", "Options", "Create"],
  nintendo: ["B", "A", "Y", "X", "D-pad up", "D-pad down", "D-pad left", "D-pad right", "L", "R", "ZL", "ZR", "LS", "RS", "+", "-"],
}
/** What is printed on a button. */
export const printed = (make: Make, button: Button): string => PRINTED[make][BUTTONS.indexOf(button)]!
/** The button that has this printed on it, or that has this name. */
export const buttonOf = (make: Make, name: string): Button | null => (isButton(name) ? name : BUTTONS[PRINTED[make].indexOf(name)] ?? null)

/** What the actions of the engine are on. The left stick walks and the right one looks. */
const USUAL: Readonly<Record<string, Button>> = { run: "left_stick", sneak: "pad_b", jump: "pad_a", use: "pad_x", throw: "right_bumper" }
/** What keys and the buttons of the mouse are on. */
const LIKE: Readonly<Record<string, Button>> = { click: "right_trigger", right_click: "left_trigger", middle_click: "right_stick", space: "pad_a", e: "pad_x", q: "right_bumper", ctrl: "pad_b", shift: "left_stick" }
/** For all other keys of a game, in this order. */
const FREE: readonly Button[] = ["pad_y", "left_bumper", "pad_right", "pad_left", "pad_up", "pad_down", "right_stick", "pad_view", "left_trigger", "right_trigger"]

/** The button of each action, for a game with these keys of its own. Actions that find none left have none. */
export function usualButtons(own: Readonly<Record<string, readonly string[]>>): Record<string, Button> {
  const out: Record<string, Button> = { ...USUAL }, left: string[] = []
  for (const [action, keys] of Object.entries(own)) {
    const button = keys.find(isButton) ?? keys.map(k => LIKE[k]).find(b => b !== undefined)
    if (button) out[action] = button
    else left.push(action)
  }
  for (const action of left) {
    const free = FREE.find(b => !Object.values(out).includes(b))
    if (free) out[action] = free
  }
  return out
}
