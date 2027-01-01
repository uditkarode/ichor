import type { Vec3, Copy } from "ichor"
// Offsets from the model pivots to the base centers used by Ichor instances.
const pivots: Record<string, Vec3> = {
  awn: [-0.70203, 2.74, 0.0],
  bench: [0.0399, -0.00025, 0.0],
  bin: [0.0, 0.005, 0.0],
  bridge: [0.0, -0.005, 0.0],
  bus: [0.0, 0.3, 0.0],
  dash: [0.0, 0.03045, 0.01936],
  frame: [0.0, -0.61865, 0.3724],
  handlebar: [0.0, -1.15328, 0.03844],
  hydrant: [0.0, 0.005, 0.0],
  ped: [-0.01477, -0.0, 0.00077],
  pole: [-1.32746, 0.0, 0.0],
  sedan: [0.0, 0.2, 0.0],
  signal: [-3.11, 0.0, 0.0625],
  sport: [0.0, 0.2, 0.0],
  suv: [0.0, 0.2, 0.0],
  tank: [0.0, -0.05, 0.0],
  taxi: [0.0, 0.2, 0.0],
  train: [30.8, 8.5, 0.0],
  trunk: [0.09634, -0.005, 0.0],
  van: [0.0, 0.3, 0.0],
  wheel: [0.0, -0.98481, 0.0],
  wires: [0.0, 7.82264, 0.0],
}
// Cars and wheels have a vertical offset and no roll. All four wheels
// of a car share the same offset, even while they turn.
export function axleOffset(name: string, rotation: Vec3, scaleY = 1): Vec3 {
  const height = pivots[name]![1] * scaleY
  if (rotation[0] === 0) return [0, height, 0]
  const a = (rotation[0] * Math.PI) / 180
  const b = (-rotation[1] * Math.PI) / 180
  const w = height * Math.sin(a)
  return [w * Math.sin(b), height * Math.cos(a), w * Math.cos(b)]
}

export function pivot(name: string, c: Copy): Copy {
  const p = pivots[name]
  if (!p) return c
  const s = typeof c.scale === "number" ? [c.scale, c.scale, c.scale] : (c.scale ?? [1, 1, 1])
  const [rx, ry, rz] = c.rotation ?? [0, 0, 0]
  const a = (rx * Math.PI) / 180,
    b = (-ry * Math.PI) / 180,
    d = (rz * Math.PI) / 180
  const x = p[0] * s[0]!,
    y = p[1] * s[1]!,
    z = p[2] * s[2]!
  const u = x * Math.cos(d) - y * Math.sin(d),
    v = x * Math.sin(d) + y * Math.cos(d),
    w = v * Math.sin(a) + z * Math.cos(a)
  return {
    ...c,
    at: [
      c.at[0] + u * Math.cos(b) + w * Math.sin(b),
      c.at[1] + v * Math.cos(a) - z * Math.sin(a),
      c.at[2] + w * Math.cos(b) - u * Math.sin(b),
    ],
  }
}
