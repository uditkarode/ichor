/**
 * Calls the kernels of a game, the Rust functions in kernels/. What a rule gives them goes over as bytes, and so does what they
 * return. A state is bytes too, which the scripts keep and never look into.
 */
import { host } from "./host.js"
import { Refusal } from "./refusal.js"
import { readKernels } from "./rust.js"
import type { Kernel, KernelFile, Type, Written } from "./rust.js"

/** How a state was made: the kernel, what a rule gave it, and its random numbers. */
interface Made { by: string; given: Record<string, unknown>; seeds: number[] }

/** What a rule holds of a kernel without looking inside. When it is printed it is a few words, and `saved` has all of it. */
export abstract class Held {
  abstract inWords(): string
  abstract saved(): object
  toJSON(): string { return this.inWords() }
}
export class State extends Held {
  readonly kernel: string
  shape = ""
  bytes: ArrayBuffer | null = null
  made: Made | null = null
  constructor(kernel: string) { super(); this.kernel = kernel }
  /** One more state with the same bytes. A call changes the one that it was given. */
  copy(): State { return Object.assign(new State(this.kernel), { shape: this.shape, bytes: this.bytes, made: this.made }) }
  inWords(): string { return `${this.kernel}, ${this.bytes ? `${Math.ceil(this.bytes.byteLength / 1024)} KB` : "empty"}` }
  saved(): object { return this.bytes ? { $kernel: this.kernel, shape: this.shape, made: this.made, bytes: inBase64(this.bytes) } : { $kernel: this.kernel } }
}
export class Copies extends Held {
  readonly count: number
  /** Three lists, each with its length before it: places, turns and sizes. The last two can be empty. */
  readonly bytes: ArrayBuffer
  constructor(count: number, bytes: ArrayBuffer) { super(); this.count = count; this.bytes = bytes }
  inWords(): string { return this.count === 1 ? "1 copy" : `${this.count} copies` }
  saved(): object { return { $copies: this.count, bytes: inBase64(this.bytes) } }
}
export const NO_COPIES = new Copies(0, new ArrayBuffer(12))

/** A call that ended in the middle. All is as it was before it. When a call ends the same way in many ticks, it tells of the first. */
export class KernelStopped extends Refusal {
  readonly tick: number
  readonly replay: string
  constructor(why: string, at: string, tick: number, replay: string) {
    super(why, at ? { at } : {})
    this.tick = tick
    this.replay = replay
  }
}

const inBase64 = (b: ArrayBuffer): string => (new Uint8Array(b) as unknown as { toBase64(): string }).toBase64()
const outOfBase64 = (t: string): ArrayBuffer => (Uint8Array as unknown as { fromBase64(t: string): { buffer: ArrayBuffer } }).fromBase64(t).buffer

// --- Data with states in it

/** A copy of plain data. `f` gives something else for an object, or nothing to go on with it. */
function mapped(x: unknown, f: (o: object) => unknown): any {
  if (x === null || typeof x !== "object") return x
  const other = f(x)
  if (other !== undefined) return other
  if (Array.isArray(x)) return x.map(y => mapped(y, f))
  return Object.fromEntries(Object.entries(x).map(([k, v]) => [k, mapped(v, f)]))
}
export const cloned = <T>(x: T): T => mapped(x, o => (o instanceof State ? o.copy() : o instanceof Held ? o : undefined))
/** Data as it can be written into a file, whole. */
export const saved = (x: unknown): unknown => mapped(x, o => (o instanceof Held ? o.saved() : undefined))
export const revived = <T>(x: T): T => mapped(x, o => {
  if ("$copies" in o) { const c = o as { $copies: number; bytes: string }; return new Copies(c.$copies, outOfBase64(c.bytes)) }
  if (!("$kernel" in o)) return undefined
  const s = o as { $kernel: string; shape?: string; made?: Made; bytes?: string }
  return Object.assign(new State(s.$kernel), s.bytes === undefined ? {} : { shape: s.shape, made: s.made, bytes: outOfBase64(s.bytes) })
})
/** Whether what a state had can go on where `now` is declared. */
export const fits = (was: unknown, now: unknown): boolean => {
  if (was === null || now === null || (!(was instanceof State) && !(now instanceof State))) return true
  return was instanceof State && now instanceof State && was.kernel === now.kernel
}

// --- Bytes

const LIMITS: Record<string, [number, number]> = { u8: [0, 255], i8: [-128, 127], u16: [0, 65535], i16: [-32768, 32767], u32: [0, 4294967295], usize: [0, 4294967295], i32: [-2147483648, 2147483647] }
const printed = (v: unknown): string => { const t = v === undefined ? "nothing" : typeof v === "function" ? "a function" : typeof v === "number" ? String(v) : JSON.stringify(v); return t.length > 60 ? `${t.slice(0, 60)}...` : t }

/** What a type is called in a sentence. */
function called(t: Type): string {
  switch (t.is) {
    case "number": return t.of.startsWith("f") ? "a number" : `a whole number from ${LIMITS[t.of]!.join(" to ")}`
    case "bool": return "true or false"
    case "text": return "a text"
    case "vec3": return "a place such as [0, 1.5, 0]"
    case "quat": return "a turn such as [0, 0, 0, 1]"
    case "option": return `${called(t.of)}, or null`
    case "list": return "a list"
    case "array": return `a list of ${t.count}`
    case "tuple": return `a list of ${t.of.length}`
    case "names": return `one of ${t.names.join(", ")}`
    case "state": return `a ${t.name}`
    default: return `a ${t.is === "struct" ? t.name : t.is}`
  }
}

class Bytes {
  private view = new DataView(new ArrayBuffer(256))
  private at = 0
  private room(n: number): number {
    const at = this.at
    this.at += n
    if (this.at > this.view.byteLength) {
      const more = new Uint8Array(Math.max(this.at, this.view.byteLength * 2))
      more.set(new Uint8Array(this.view.buffer, 0, at))
      this.view = new DataView(more.buffer)
    }
    return at
  }
  u8(x: number): void { const at = this.room(1); this.view.setUint8(at, x) }
  u32(x: number): void { const at = this.room(4); this.view.setUint32(at, x, true) }
  number(of: string, x: number): void {
    switch (of) {
      case "f32": { const at = this.room(4); return this.view.setFloat32(at, x, true) }
      case "f64": { const at = this.room(8); return this.view.setFloat64(at, x, true) }
      case "u8": case "i8": { const at = this.room(1); return this.view.setInt8(at, x) }
      case "u16": case "i16": { const at = this.room(2); return this.view.setInt16(at, x, true) }
      default: return this.u32(x)
    }
  }
  /** What was written since the last time. */
  take(): ArrayBuffer { const out = (this.view.buffer as ArrayBuffer).slice(0, this.at); this.at = 0; return out }

  /** Writes a value of a rule. `what` is what a mistake calls it. */
  put(t: Type, v: unknown, what: string): void {
    const no = (): Refusal => new Refusal(`${what} has to be ${called(t)}, and it is ${printed(v)}`)
    const list = (count: number | null): unknown[] => { if (!Array.isArray(v) || (count !== null && v.length !== count)) throw no(); return v }
    switch (t.is) {
      case "number": {
        const limits = LIMITS[t.of]
        if (typeof v !== "number" || !Number.isFinite(t.of === "f32" ? Math.fround(v) : v) || (limits && (!Number.isInteger(v) || v < limits[0] || v > limits[1]))) throw no()
        return this.number(t.of, v)
      }
      case "bool": if (typeof v !== "boolean") throw no(); return this.u8(v ? 1 : 0)
      case "text": {
        if (typeof v !== "string") throw no()
        const bytes = encodeURIComponent(v.replace(/[\ud800-\udfff]/gu, "\ufffd")).replace(/%(..)/g, (_, h: string) => String.fromCharCode(parseInt(h, 16)))
        this.u32(bytes.length)
        for (let i = 0; i < bytes.length; i++) this.u8(bytes.charCodeAt(i))
        return
      }
      case "vec3": case "quat": list(t.is === "vec3" ? 3 : 4).forEach((x, i) => this.put({ is: "number", of: "f32" }, x, `${what}[${i}]`)); return
      case "option": this.u8(v === null || v === undefined ? 0 : 1); if (v !== null && v !== undefined) this.put(t.of, v, what); return
      case "list": this.u32(list(null).length); list(null).forEach((x, i) => this.put(t.of, x, `${what}[${i}]`)); return
      case "array": list(t.count).forEach((x, i) => this.put(t.of, x, `${what}[${i}]`)); return
      case "tuple": list(t.of.length).forEach((x, i) => this.put(t.of[i]!, x, `${what}[${i}]`)); return
      case "struct": {
        if (v === null || typeof v !== "object") throw no()
        for (const [name, x] of t.fields) this.put(x, (v as Record<string, unknown>)[name], `${what}.${name}`)
        return
      }
      case "names": { const n = t.names.indexOf(v as string); if (n < 0) throw no(); return this.u32(n) }
      default: throw no()
    }
  }
}

class Reader {
  private readonly from: ArrayBuffer
  private readonly view: DataView
  at = 0
  constructor(from: ArrayBuffer) { this.from = from; this.view = new DataView(from) }
  private next(n: number): number { const at = this.at; this.at += n; return at }
  u32(): number { return this.view.getUint32(this.next(4), true) }
  part(n: number): ArrayBuffer { const at = this.next(n); return this.from.slice(at, at + n) }
  /** A state with its length before it, which stays a part of it. */
  state(): ArrayBuffer { return this.part(4 + this.view.getUint32(this.at, true)) }
  number(of: string): number {
    switch (of) {
      case "f32": return this.view.getFloat32(this.next(4), true)
      case "f64": return this.view.getFloat64(this.next(8), true)
      case "u8": return this.view.getUint8(this.next(1))
      case "i8": return this.view.getInt8(this.next(1))
      case "u16": return this.view.getUint16(this.next(2), true)
      case "i16": return this.view.getInt16(this.next(2), true)
      case "i32": return this.view.getInt32(this.next(4), true)
      default: return this.u32()
    }
  }
  take(t: Type): unknown {
    const many = (n: number, of: Type): unknown[] => (of.is === "number" && of.of === "f32" ? Array.from(new Float32Array(this.part(4 * n))) : Array.from({ length: n }, () => this.take(of)))
    switch (t.is) {
      case "number": return this.number(t.of)
      case "bool": return this.number("u8") !== 0
      case "text": return decodeURIComponent(Array.from(new Uint8Array(this.part(this.u32())), b => `%${b.toString(16).padStart(2, "0")}`).join(""))
      case "vec3": return many(3, { is: "number", of: "f32" })
      case "quat": return many(4, { is: "number", of: "f32" })
      case "option": return this.number("u8") ? this.take(t.of) : null
      case "list": return many(this.u32(), t.of)
      case "array": return many(t.count, t.of)
      case "tuple": return t.of.map(x => this.take(x))
      case "struct": return Object.fromEntries(t.fields.map(([name, x]) => [name, this.take(x)]))
      case "names": return t.names[this.u32()]
      case "copies": {
        const from = this.at
        const count = this.u32()
        this.next(12 * count)
        this.next(16 * this.u32())
        this.next(4 * this.u32())
        return new Copies(count, this.from.slice(from, this.at))
      }
      case "rng": this.next(8); return "random numbers"
      case "state": { const s = new State(t.name); s.bytes = this.state(); return s }
      default: return undefined
    }
  }
}

// --- Calls

/** The world that runs, for its random numbers and its tick. */
export interface Dice { s: { dice: number; tick: number }; random(): number }
let world: Dice | null = null
/** The files with failed calls and their ticks, so that a rule that fails in every tick writes one file. */
const kept = new Map<string, { tick: number; replay: string }>()
export function useWorld(w: Dice): void { world = w; kept.clear() }

/** What the kernels take, for a call from a file: a call fits only when it is the same. */
const takesOf = (k: Kernel): string => JSON.stringify(k.takes.map(p => [p.name, p.type.is === "state" ? shapes.get(p.type.name) : p.type]))
const shapes = new Map<string, string>()
const kernels = new Map<string, Kernel>()
/** The most text that a state remembers of how it was made. */
const REMEMBERED = 4096

/** An example of how a state is made. */
function making(state: string): string {
  for (const [name, k] of kernels) {
    if (k.gives.is !== "state" || k.gives.name !== state) continue
    const given = k.takes.filter(p => p.type.is !== "state" && p.type.is !== "rng").map(p => `${p.name}: ${p.type.is === "vec3" ? "self.at" : p.type.is === "number" ? "100" : "..."}`)
    return `self.${state.slice(state.indexOf(".") + 1).toLowerCase()} = ${name}(${given.length ? `{ ${given.join(", ")} }` : ""})`
  }
  return `a kernel that returns ${state.slice(state.indexOf(".") + 1)}`
}

function call(name: string, states: readonly State[], given: Record<string, unknown>, seeds: number[] | null): unknown {
  const k = kernels.get(name)!
  const dice = world?.s.dice ?? 0
  const drawn: number[] = []
  const draw = (): number => {
    if (seeds) return seeds[drawn.length] ?? 0
    if (!world) throw new Refusal(`${name} takes random numbers, which come from the world. Call it in a rule`)
    return Math.floor(world.random() * 4294967296)
  }
  const to = new Bytes()
  const parts: ArrayBuffer[] = []
  let next = 0
  for (const p of k.takes) {
    if (p.type.is === "rng") { for (let i = 0; i < 2; i++) { drawn.push(draw()); to.u32(drawn[drawn.length - 1]!) } continue }
    if (p.type.is !== "state") { to.put(p.type, given[p.name], `${p.name} of ${name}`); continue }
    const s = states[next++]
    if (!(s instanceof State) || s.kernel !== p.type.name) throw new Refusal(`${name} takes a ${p.type.name} for ${p.name}, and it got ${printed(s)}`)
    if (!s.bytes) throw new Refusal(`the ${p.name} that ${name} takes is empty. Make it first`, { example: making(s.kernel) })
    parts.push(to.take(), s.bytes)
  }
  parts.push(to.take())
  const back = host.kernel(name, parts)
  if (typeof back === "string") {
    if (world) world.s.dice = dice
    const { why, at } = JSON.parse(back) as { why: string; at: string }
    const same = `${name} ${at} ${why}`
    let first = kept.get(same)
    if (!first) {
      const tick = world?.s.tick ?? 0
      kept.set(same, (first = { tick, replay: host.keepCall(`${name}-${tick}`, { kernel: name, takes: takesOf(k), why, at }, parts) }))
    }
    throw new KernelStopped(why, at, first.tick, first.replay)
  }
  const from = new Reader(back)
  let changed = 0
  for (const p of k.takes) if (p.type.is === "state") { const s = states[changed++]!; if (p.changes) s.bytes = from.state() }
  const out = from.take(k.gives)
  if (out instanceof State) {
    out.shape = shapes.get(out.kernel)!
    const text = states.length ? null : JSON.stringify(given)
    out.made = text !== null && text.length <= REMEMBERED ? { by: name, given: JSON.parse(text) as Made["given"], seeds: drawn } : null
  }
  return out
}

/** What `import { moths } from "kernels"` gives, by the names of the files. */
export const files: Record<string, object> = {}

/** Reads the Rust files. After this `files` has what rules call. */
export function openKernels(given: { name: string; text: string }[]): Written & { module: string } {
  const w = readKernels(given)
  for (const f of w.files) files[f.name] = faceOf(f)
  return { ...w, module: `import * as kernels from 'runtime/kernels.js'\n${w.files.map(f => `export const ${f.name} = kernels.files.${f.name}\n`).join("")}` }
}
function faceOf(f: KernelFile): object {
  const face: Record<string, unknown> = {}
  for (const [name, s] of f.states) { shapes.set(`${f.name}.${name}`, s.shape); face[name] = new State(`${f.name}.${name}`) }
  for (const k of f.kernels) {
    const name = `${f.name}.${k.name}`
    kernels.set(name, k)
    const states = k.takes.filter(p => p.type.is === "state").length
    face[k.name] = (...all: unknown[]) => call(name, all.slice(0, states) as State[], (all[states] ?? {}) as Record<string, unknown>, null)
  }
  return Object.freeze(face)
}

/** Makes states anew whose struct is another one since they were saved. Returns what it did, one text for each. */
export function renewed(owner: string, data: Record<string, unknown>): string[] {
  const out: string[] = []
  const go = (path: string, x: unknown, set: (y: unknown) => void): void => {
    if (x === null || typeof x !== "object") return
    if (!(x instanceof State)) { if (!(x instanceof Held)) for (const [k, v] of Object.entries(x)) go(`${path}.${k}`, v, y => { (x as Record<string, unknown>)[k] = y }); return }
    const shape = shapes.get(x.kernel)
    if (!x.bytes || shape === x.shape) return
    if (shape === undefined) { set(null); out.push(`${path} is null, since there is no ${x.kernel} in kernels/ any more`); return }
    let again: unknown = null
    try { if (x.made && kernels.has(x.made.by)) again = call(x.made.by, [], x.made.given, x.made.seeds) } catch (e) { if (!(e instanceof Refusal)) throw e }
    const good = again instanceof State && again.kernel === x.kernel
    set(good ? again : new State(x.kernel))
    out.push(good ? `${path} was made again with ${x.made!.by}, since ${x.kernel} has other fields` : `${path} is empty, since ${x.kernel} has other fields. Make it with: ${making(x.kernel)}`)
  }
  go(owner, data, () => {})
  return out
}

/** Runs a call again that `host.keepCall` wrote down. Returns what the kernel was given and what came of it. */
export function callAgain(header: string): object {
  const { kernel, takes } = JSON.parse(header) as { kernel: string; takes: string }
  const k = kernels.get(kernel)
  if (!k) throw new Refusal(`the file is about ${kernel}, which kernels/ does not have`, { valid: [...kernels.keys()] })
  if (takes !== takesOf(k)) throw new Refusal(`${kernel} takes other arguments than it did in the file. Get a new one with: ichor try`)
  const bytes = host.keptCall()
  const from = new Reader(bytes)
  const given = Object.fromEntries(k.takes.map(p => [p.name, from.take(p.type)]))
  const back = host.kernel(kernel, [bytes])
  if (typeof back === "string") { const { why, at } = JSON.parse(back) as { why: string; at: string }; return { ok: false, failed: [{ why, ...(at ? { at } : {}) }], kernel, given } }
  const to = new Reader(back)
  const changed = Object.fromEntries(k.takes.filter(p => p.changes).map(p => [p.name, to.take(p.type)]))
  const result = to.take(k.gives)
  return { ok: true, kernel, given, ...changed, ...(result === undefined ? {} : { result }) }
}
