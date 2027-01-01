import type { Copy, MeshDef, RenderData, Vec3 } from "ichor"
import type { ModelDef } from "./defs.js"
import type { V3, Q4 } from "./host.js"
import { Copies } from "./kernels.js"
import { Refusal } from "./refusal.js"
import { RADIANS, turned, unit } from "./vec.js"

const { sin, cos, fround } = Math
const finite = (x: number) => typeof x === "number" && Number.isFinite(fround(x))
function vector(v: readonly number[], n: number, name: string) {
  if (v.length === n) {
    let i = 0
    while (i < n && finite(v[i]!)) i++
    if (i === n) return
  }
  throw new Refusal(name + " needs " + n + " finite numbers")
}

type Output = number[] | Float32Array
function writeScale(out: Output, i: number, s: number | Vec3 = 1) {
  if (typeof s === "number") {
    if (!finite(s)) throw new Refusal("scale needs 3 finite numbers")
    if (s <= 0) throw new Refusal("scale needs positive numbers")
    out[i] = out[i + 1] = out[i + 2] = s
  } else {
    vector(s, 3, "scale")
    if (s[0] <= 0 || s[1] <= 0 || s[2] <= 0) throw new Refusal("scale needs positive numbers")
    out[i] = s[0]
    out[i + 1] = s[1]
    out[i + 2] = s[2]
  }
}
export function scaleOf(s?: number | Vec3): V3 {
  const v: V3 = [1, 1, 1]
  writeScale(v, 0, s)
  return v
}

// Heading * tilt * roll in the same order as Pose. Expand the two products
// here to write directly into a batch without any intermediate quaternions.
function writeRotation(out: Output, i: number, x: number, y: number, z: number) {
  const a = x * RADIANS / 2, b = -y * RADIANS / 2
  const sx = x === 0 ? 0 : sin(a), cx = x === 0 ? 1 : cos(a)
  const sy = y === 0 ? 0 : sin(b), cy = y === 0 ? 1 : cos(b)
  const qx = cy * sx, qy = sy * cx, qz = -sy * sx, qw = cy * cx
  if (z === 0) {
    out[i] = qx
    out[i + 1] = qy
    out[i + 2] = qz
    out[i + 3] = qw
  } else {
    const c = z * RADIANS / 2, sz = sin(c), cz = cos(c)
    out[i] = qx * cz + qy * sz
    out[i + 1] = qy * cz - qx * sz
    out[i + 2] = qw * sz + qz * cz
    out[i + 3] = qw * cz - qz * sz
  }
}
export function rotation(x: number, y: number, z: number): Q4 {
  const q: Q4 = [0, 0, 0, 1]
  writeRotation(q, 0, x, y, z)
  return q
}

const tagNumber = (x: number): boolean => Number.isInteger(x) && x >= 0 && x <= 0xffffff
function writeAttributes(out: Output, i: number, o: RenderData) {
  const tag = o.renderTag ?? 0, layers = o.layers ?? 1
  if (!tagNumber(tag) || !tagNumber(layers)) throw new Refusal("renderTag and layers need unsigned 24-bit integers")
  out[i] = tag
  out[i + 1] = layers
  const data = o.shaderData
  if (data == null) {
    out[i + 2] = out[i + 3] = out[i + 4] = out[i + 5] = 0
  } else {
    vector(data, 4, "shaderData")
    out[i + 2] = data[0]
    out[i + 3] = data[1]
    out[i + 4] = data[2]
    out[i + 5] = data[3]
  }
}
export function attributes(o: RenderData): number[] {
  const out: number[] = []
  writeAttributes(out, 0, o)
  return out
}

// Rust batches begin with their count. The high bit distinguishes interleaved TypeScript records.
export function copies(list: readonly Copy[], reuse?: Copies): Copies {
  const count = list.length, bytes = 4 + count * 64
  const buffer = reuse instanceof Copies && reuse.bytes.byteLength === bytes ? reuse.bytes : new ArrayBuffer(bytes)
  new Uint32Array(buffer)[0] = 0x80000000 | count
  const out = new Float32Array(buffer, 4)
  for (let i = 0; i < count; i++) {
    const item = list[i]!, { at, rotation: r } = item, k = 16 * i
    vector(at, 3, "copy.at")
    out[k] = at[0]
    out[k + 1] = at[1]
    out[k + 2] = at[2]
    if (r == null) {
      out[k + 3] = out[k + 4] = out[k + 5] = 0
      out[k + 6] = 1
    } else {
      vector(r, 3, "copy.rotation")
      writeRotation(out, k + 3, r[0], r[1], r[2])
    }
    writeScale(out, k + 7, item.scale)
    writeAttributes(out, k + 10, item)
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
    const a = points[indices[i]!]!, b = points[indices[i + 1]!]!, c = points[indices[i + 2]!]!
    const x = b[0] - a[0], y = b[1] - a[1], z = b[2] - a[2]
    const u = c[0] - a[0], v = c[1] - a[1], w = c[2] - a[2]
    const nx = y * w - z * v, ny = z * u - x * w, nz = x * v - y * u
    for (let j = i; j < i + 3; j++) {
      const n = ns[indices[j]!]!
      n[0] += nx
      n[1] += ny
      n[2] += nz
    }
  }
  for (const n of ns) {
    const size = Math.hypot(n[0], n[1], n[2])
    if (size) {
      n[0] /= size
      n[1] /= size
      n[2] /= size
    } else n[1] = 1
  }
  return { positions: points, normals: ns }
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
  const [y, x, z] = part.turn ?? [0, 0, 0], q = x || y || z ? rotation(x, y, z) : null
  const at = part.at ?? [0, 0, 0]
  const data = new Array<number>(positions.length * 6)
  for (let i = 0; i < positions.length; i++) {
    const p = q ? turned(q, v.positions[i]!) : v.positions[i]!
    const n = q ? turned(q, v.normals[i]!) : v.normals[i]!
    const k = i * 6
    data[k] = at[0] + p[0]
    data[k + 1] = at[1] + p[1]
    data[k + 2] = at[2] + p[2]
    data[k + 3] = n[0]
    data[k + 4] = n[1]
    data[k + 5] = n[2]
  }
  return data
}

export function mesh({ positions, indices, normals, uvs, material, dynamic }: MeshDef) {
  if (!indices.length || indices.length % 3 !== 0 || indices.some(i => !Number.isInteger(i) || i < 0 || i >= positions.length))
    throw new Refusal("mesh indices need triples of vertex numbers within positions")
  if (uvs && uvs.length !== positions.length) throw new Refusal("mesh needs one UV pair per vertex")
  for (const uv of uvs ?? []) vector(uv, 2, "mesh UV")
  return { geometry: { ...vertices(positions, indices, normals), indices: [...indices], uvs, dynamic }, material }
}
