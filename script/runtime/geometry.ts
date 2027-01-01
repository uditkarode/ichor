import type { Copy, MeshDef, RenderData, Vec3 } from "ichor"
import type { ModelDef } from "./defs.js"
import type { V3, Q4 } from "./host.js"
import { Copies } from "./kernels.js"
import { Refusal } from "./refusal.js"
import { add, byHeading, byTilt, RADIANS, sub, times, turned, unit } from "./vec.js"

const finite = (x: number) => typeof x === "number" && Number.isFinite(Math.fround(x))
function vector(v: readonly number[], n: number, name: string) {
  if (v.length !== n || !v.every(finite)) throw new Refusal(name + " needs " + n + " finite numbers")
}
export function scaleOf(s: number | Vec3 = 1): V3 {
  const v: V3 = typeof s === "number" ? [s, s, s] : [...s]
  vector(v, 3, "scale")
  if (v.some(x => x <= 0)) throw new Refusal("scale needs positive numbers")
  return v
}
export function rotation(x: number, y: number, z: number): Q4 {
  const q = times(byHeading(y * RADIANS), byTilt(x * RADIANS))
  return z === 0 ? q : times(q, [0, 0, Math.sin(z * RADIANS / 2), Math.cos(z * RADIANS / 2)])
}
export function attributes(o: RenderData): number[] {
  const tag = o.renderTag ?? 0, layers = o.layers ?? 1
  for (const x of [tag, layers]) if (!Number.isInteger(x) || x < 0 || x > 0xffffff) throw new Refusal("renderTag and layers need unsigned 24-bit integers")
  const data = o.shaderData ?? [0, 0, 0, 0]
  vector(data, 4, "shaderData")
  return [tag, layers, ...data]
}

// Rust batches begin with their count. The high bit distinguishes interleaved TypeScript records.
export function copies(list: readonly Copy[], reuse?: Copies): Copies {
  const count = list.length, bytes = 4 + count * 64
  const buffer = reuse instanceof Copies && reuse.bytes.byteLength === bytes ? reuse.bytes : new ArrayBuffer(bytes)
  new Uint32Array(buffer)[0] = 0x80000000 | count
  const out = new Float32Array(buffer, 4)
  for (let i = 0; i < count; i++) {
    const item = list[i]!, r = item.rotation ?? [0, 0, 0]
    vector(item.at, 3, "copy.at")
    vector(r, 3, "copy.rotation")
    out.set(item.at, 16 * i)
    out.set(rotation(...r), 16 * i + 3)
    out.set(scaleOf(item.scale), 16 * i + 7)
    out.set(attributes(item), 16 * i + 10)
  }
  return new Copies(count, buffer)
}

export function vertices(positions: readonly Vec3[], indices: readonly number[], normals?: readonly Vec3[]) {
  const points = positions.map((p): V3 => { vector(p, 3, "mesh position"); return [...p] })
  if (normals && normals.length !== points.length) throw new Refusal("mesh needs one normal per vertex")
  const ns = points.map((_, i): V3 => {
    if (!normals) return [0, 0, 0]
    vector(normals[i]!, 3, "mesh normal")
    const n = unit([...normals[i]!])
    if (n.every(x => x === 0)) throw new Refusal("mesh normal must be nonzero")
    return n
  })
  if (!normals) for (let i = 0; i < indices.length; i += 3) {
    const a = indices[i]!, b = indices[i + 1]!, c = indices[i + 2]!
    const [x, y, z] = sub(points[b]!, points[a]!), [u, v, w] = sub(points[c]!, points[a]!)
    const n: V3 = [y * w - z * v, z * u - x * w, x * v - y * u]
    for (const k of [a, b, c]) ns[k] = add(ns[k]!, n)
  }
  return { positions: points, normals: ns.map((n): V3 => {
    const size = Math.hypot(...n)
    return size ? [n[0] / size, n[1] / size, n[2] / size] : [0, 1, 0]
  }) }
}

type DynamicPart = { geometry: MeshDef; at?: V3; turn?: V3 }
export function dynamicPart(model?: ModelDef): DynamicPart | undefined {
  const part = model?.parts?.[0] as DynamicPart | undefined
  return part?.geometry?.dynamic ? part : undefined
}

// Scene.add_parts bakes the part transform into the model's vertices at load time.
// Part.turn is heading, tilt, roll, unlike the XYZ order in a thing's pose.
export function deformation(part: DynamicPart, positions: readonly Vec3[], normals?: readonly Vec3[]): number[] {
  const v = vertices(positions, part.geometry.indices, normals)
  const [y, x, z] = part.turn ?? [0, 0, 0], q = rotation(x, y, z)
  const at = part.at ?? [0, 0, 0]
  return v.positions.flatMap((p, i) => [...add(at, turned(q, p)), ...turned(q, v.normals[i]!)])
}

export function mesh({ positions, indices, normals, uvs, material, dynamic }: MeshDef) {
  if (!indices.length || indices.length % 3 !== 0 || indices.some(i => !Number.isInteger(i) || i < 0 || i >= positions.length))
    throw new Refusal("mesh indices need triples of vertex numbers within positions")
  if (uvs && uvs.length !== positions.length) throw new Refusal("mesh needs one UV pair per vertex")
  for (const uv of uvs ?? []) vector(uv, 2, "mesh UV")
  return { geometry: { ...vertices(positions, indices, normals), indices: [...indices], uvs, dynamic }, material }
}
