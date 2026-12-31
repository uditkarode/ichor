import type { Event } from "ichor"

export const SIDE = 0.56
const JACKET = { far: 2.32, height: 1.21, down: 4 }
export const FULL = { far: 3.78, height: 0.84, down: 5 }
export const OPENING = { ...JACKET, turn: 0 }
export const closeUp = (far: number, full = FULL) => far < (JACKET.far + full.far) / 2

const clamp = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value))

export function reframe({ world, player }: Event, reset: boolean, home = JACKET, full = FULL) {
  const aim = world.state.aim
  Object.assign(aim, reset ? home : closeUp(aim.far, full) ? full : JACKET)
  if (reset) {
    // Return to the wearer's front by the shorter route, even after several turns.
    const turn = world.camera.turn
    const front = player.heading - 180 + OPENING.turn
    aim.turn = front + 360 * Math.round((turn - front) / 360)
  }
}

export function moveCamera({ world, player }: Event, side = SIDE) {
  const { camera, dt, state } = world
  const { aim } = state
  const input = camera.input
  if (!input) return
  const pan = player.isDown("pan")
  const lift = Number(player.isDown("raise")) - Number(player.isDown("lower"))
  aim.far = clamp(aim.far * Math.exp(input.wheel * 0.007), 0.78, 4.1)
  aim.height = clamp(aim.height + lift * dt + (pan ? input.up * 0.012 : 0), 0.26, 1.62)
  aim.turn += input.right
  // Let the mouse respond quickly while a wheel notch or a preset settles more gently.
  const look = 1 - Math.exp(-38 * dt), slide = 1 - Math.exp(-14 * dt)
  state.height += (aim.height - state.height) * slide
  const far = camera.far + (aim.far - camera.far) * slide
  // Tilt only as far as keeps the lens clear of the floor, even at the lowest hem.
  const lowest = -Math.asin(Math.min(1, (state.height - 0.2) / far)) * 180 / Math.PI
  aim.down = clamp(aim.down - (pan ? 0 : input.up), Math.max(-25, lowest), 55)
  const down = Math.max(lowest, camera.down + (aim.down - camera.down) * look)
  const turn = (aim.turn - camera.turn) * look
  // Frame both at the opening distance and center the wearer on a close zoom.
  const right = side * Math.cos((camera.turn + turn) * Math.PI / 180) * clamp((far - 1) / (JACKET.far - 1), 0, 1)
  camera.orbit(turn, down - camera.down, { far, height: state.height, right })
}
