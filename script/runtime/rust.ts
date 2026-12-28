/**
 * Reads the Rust files in kernels/: which functions a rule can call, what they take and return, and which structs are state.
 * From that it writes their types for TypeScript, and the Rust code around each kernel that turns bytes into its arguments.
 * The compiler checks all the rest.
 */
import { nearest, Refusal } from "./refusal.js"

type Whole = "u8" | "i8" | "u16" | "i16" | "u32" | "i32" | "usize" | "isize" | "u64" | "i64"
/** What goes into a kernel and comes out of it, or stays in its state. Its bytes are those of `Data` in script/kernels/ichor.rs. */
export type Type =
  | { is: "number"; of: Whole | "f32" | "f64" }
  | { is: "bool" | "text" | "vec3" | "quat" | "copies" | "rng" | "nothing" }
  | { is: "option" | "list"; of: Type }
  | { is: "array"; of: Type; count: number }
  | { is: "tuple"; of: Type[] }
  | { is: "map"; key: Type; of: Type }
  | { is: "struct"; name: string; fields: [name: string, type: Type][] }
  | { is: "names"; name: string; names: string[] }
  | { is: "state"; /** With its file: "moths.Swarm". */ name: string }

export interface Param {
  name: string
  type: Type
  /** Whether the kernel changes it, for states. */
  changes: boolean
}
export interface Kernel { name: string; about: string; takes: Param[]; gives: Type }
/** What one file has. States are there with their shape: all fields with their types, as one text. */
export interface KernelFile { name: string; about: string; kernels: Kernel[]; states: Map<string, { shape: string; about: string }> }

/** What the engine writes from the files. */
export interface Written {
  files: KernelFile[]
  /** The Rust files to compile, and the first of them, which names the others. */
  rust: { name: string; text: string }[]
  types: string
  problems: Refusal[]
}

// --- Words

type Kind = "space" | "doc" | "text" | "char" | "life" | "word" | "number" | "mark"
interface Token { kind: Kind; text: string; line: number; from: number; to: number; /** The number of the bracket that belongs to this one. */ other: number }

const KINDS: [Kind, RegExp][] = [
  ["space", /\s+/uy],
  ["doc", /\/\/\/(?!\/)[^\n]*|\/\*\*(?![*/])[^]*?\*\//uy],
  ["space", /\/\/[^\n]*/uy],
  ["text", /[bc]?r(#*)"[^]*?"\1|[bc]?"(?:[^"\\]|\\[^])*"/uy],
  ["char", /b?'(?:[^'\\]|\\u\{[^}]*\}|\\x..|\\.)'/uy],
  ["life", /'\w+/uy],
  ["word", /(?:r#)?[\p{L}_][\p{L}\p{N}_]*/uy],
  ["number", /\d\w*(?:\.\d\w*)?/uy],
  ["mark", /[^]/uy],
]
const CLOSES: Record<string, string> = { "(": ")", "[": "]", "{": "}" }

function tokens(file: string, text: string): Token[] {
  const out: Token[] = []
  const open: number[] = []
  let line = 1
  let at = 0
  while (at < text.length) {
    let kind: Kind = "space"
    let part = ""
    if (text.startsWith("/*", at) && !/^\/\*\*[^*/]/.test(text.slice(at, at + 4))) {
      // Comments can hold comments.
      let deep = 0
      let end = at
      do {
        if (text.startsWith("/*", end)) { deep++; end += 2 } else if (text.startsWith("*/", end)) { deep--; end += 2 } else end++
      } while (deep && end < text.length)
      part = text.slice(at, end)
    } else for (const [k, rule] of KINDS) {
      rule.lastIndex = at
      const m = rule.exec(text)
      if (m) { kind = k; part = m[0]; break }
    }
    if (kind !== "space") {
      const t: Token = { kind, text: part, line, from: at, to: at + part.length, other: -1 }
      if (kind === "mark" && part in CLOSES) open.push(out.length)
      if (kind === "mark" && /[)\]}]/.test(part)) {
        const from = open.pop()
        if (from === undefined || CLOSES[out[from]!.text] !== part) throw new Refusal(from === undefined ? `this "${part}" closes nothing` : `the "${out[from]!.text}" of line ${out[from]!.line} is not closed before this "${part}"`, { at: `${file}:${line}` })
        t.other = from
        out[from]!.other = out.length
      }
      out.push(t)
    }
    line += part.split("\n").length - 1
    at += part.length
  }
  const last = open.pop()
  if (last !== undefined) throw new Refusal(`this "${out[last]!.text}" is never closed`, { at: `${file}:${out[last]!.line}` })
  return out
}

// --- What a file has

/** A type as the file spells it. `name` is the last word of its path, or [], [;] and () for lists, arrays and tuples. */
interface Spelled { ref: "" | "&" | "&mut"; name: string; of: Spelled[]; count: string; text: string; line: number }
interface Item { name: string; line: number; about: string; state: boolean }
interface Struct extends Item { fields: { name: string; type: Spelled; about: string }[] | null; generic: boolean }
interface Enum extends Item { names: string[] | null }
interface Fn extends Item { params: { name: string; type: Spelled; line: number }[]; gives: Spelled | null }
interface Source {
  name: string
  file: string
  about: string
  text: string
  structs: Map<string, Struct>
  enums: Map<string, Enum>
  aliases: Map<string, Spelled>
  numbers: Map<string, number>
  kernels: Fn[]
  /** Changes to the text, which keep all lines where they are. */
  edits: { from: number; to: number; text: string }[]
}

const commentOf = (docs: string[]): string => docs.map(d => (d.startsWith("///") ? d.slice(3) : d.slice(3, -2).replace(/^\s*\* ?/gm, "")).replace(/^ /, "")).join("\n").trim()
const plainName = (word: string): string => word.replace(/^r#/, "")
const EXAMPLE = "#[kernel]\npub fn step(swarm: &mut Swarm, dt: f32, bulb: Vec3) -> f32 { … }"
const STATE_EXAMPLE = "#[state]\npub struct Swarm { at: Vec<Vec3>, rng: Rng }"
/** Types that keep something between two calls in a program, which kernels have no use for. */
const KEEPS = /^(Atomic\w+|Cell|RefCell|OnceCell|OnceLock|LazyCell|LazyLock|Mutex|RwLock)$/

function read(name: string, text: string): Source {
  const file = `kernels/${name}.rs`
  const t = tokens(file, text)
  const out: Source = { name, file, about: "", text, structs: new Map(), enums: new Map(), aliases: new Map(), numbers: new Map(), kernels: [], edits: [] }
  const is = (i: number, ...texts: string[]): boolean => texts.every((x, k) => t[i + k]?.text === x)
  const line = (i: number): number => (t[i] ?? t[t.length - 1])?.line ?? 1
  const no = (i: number, why: string, more: { valid?: readonly string[]; example?: string } = {}): Refusal => new Refusal(why, { at: `${file}:${line(i)}`, ...more })

  /** The type that begins at a token, and the token behind it. */
  const type = (i: number): [Spelled, number] => {
    const from = i
    let ref: Spelled["ref"] = ""
    while (is(i, "&") || t[i]?.kind === "life" || (ref && is(i, "mut"))) { if (is(i, "&")) ref = "&"; else if (is(i, "mut")) ref = "&mut"; i++ }
    const made = (name_: string, of: Spelled[], end: number, count = ""): [Spelled, number] => [{ ref, name: name_, of, count, text: text.slice(t[from]!.from, t[end - 1]!.to), line: line(from) }, end]
    if (is(i, "[")) {
      const [of, end] = type(i + 1)
      return made(is(end, ";") ? "[;]" : "[]", [of], t[i]!.other + 1, is(end, ";") ? text.slice(t[end]!.to, t[t[i]!.other]!.from).trim() : "")
    }
    if (is(i, "(")) {
      const of: Spelled[] = []
      const end = t[i]!.other
      for (let k = i + 1; k < end; k++) { const [x, next] = type(k); of.push(x); k = next }
      return made("()", of, end + 1)
    }
    if (is(i, "impl") || is(i, "dyn") || is(i, "fn")) throw no(i, "a kernel takes and returns data, and this is a function or a trait", { example: EXAMPLE })
    if (t[i]?.kind !== "word") throw no(i, `a type was expected here, and there is ${t[i] ? `"${t[i]!.text}"` : "the end of the file"}`)
    let last = t[i]!.text
    while (is(i + 1, ":", ":") && t[i + 3]?.kind === "word") { i += 3; last = t[i]!.text }
    const of: Spelled[] = []
    if (is(i + 1, "<")) {
      let k = i + 2
      while (!is(k, ">")) {
        if (t[k]?.kind === "life") { k++; if (is(k, ",")) k++; continue }
        const [x, next] = type(k)
        of.push(x)
        k = is(next, ",") ? next + 1 : next
        if (next >= t.length || (!is(next, ",") && !is(next, ">"))) throw no(next, "this type can't be read")
      }
      return made(plainName(last), of, k + 1)
    }
    return made(plainName(last), of, i + 1)
  }

  const params = (i: number): Fn["params"] => {
    const out_: Fn["params"] = []
    const end = t[i]!.other
    for (let k = i + 1; k < end; k++) {
      if (is(k, "mut")) k++
      const bad = is(k, "self") || is(k, "&", "self") || is(k, "&", "mut", "self")
      if (bad || t[k]?.kind !== "word" || !is(k + 1, ":")) throw no(k, bad ? "a kernel is a function by itself, so it has no self" : "each argument of a kernel needs a name of its own", { example: EXAMPLE })
      const [x, next] = type(k + 2)
      out_.push({ name: plainName(t[k]!.text), type: x, line: line(k) })
      k = next
    }
    return out_
  }
  const fields = (i: number): NonNullable<Struct["fields"]> => {
    const out_: NonNullable<Struct["fields"]> = []
    const end = t[i]!.other
    let docs: string[] = []
    for (let k = i + 1; k < end; k++) {
      if (t[k]!.kind === "doc") { docs.push(t[k]!.text); continue }
      if (is(k, "#", "[")) { k = t[k + 1]!.other; continue }
      if (is(k, "pub")) k += is(k + 1, "(") ? t[k + 1]!.other - k + 1 : 1
      const [x, next] = type(k + 2)
      out_.push({ name: plainName(t[k]!.text), type: x, about: commentOf(docs) })
      docs = []
      k = next
    }
    return out_
  }
  const names = (i: number): string[] | null => {
    const out_: string[] = []
    const end = t[i]!.other
    for (let k = i + 1; k < end; k++) {
      if (t[k]!.kind === "doc") continue
      if (is(k, "#", "[")) { k = t[k + 1]!.other; continue }
      if (is(k + 1, "(") || is(k + 1, "{")) return null
      out_.push(plainName(t[k]!.text))
      while (k < end && !is(k, ",")) k++
    }
    return out_
  }

  // Comments at the top of the file are about the file.
  const top = /^(?:\s*\/\/![^\n]*\n?)+/.exec(text)
  if (top) out.about = top[0].split("\n").map(l => l.replace(/^\s*\/\/! ?/, "")).join("\n").trim()

  let docs: string[] = []
  let marks: { name: string; at: number }[] = []
  let begins = -1
  for (let i = 0; i < t.length;) {
    if (t[i]!.kind === "doc") { docs.push(t[i]!.text); i++; continue }
    if (is(i, "#", "!")) { i = (t[i + 2]?.other ?? i + 1) + 1; continue }
    if (is(i, "#", "[")) {
      const end = t[i + 1]!.other
      const inside = t.slice(i + 2, end).map(x => x.text).join("")
      const word = /^(?:ichor::)?(kernel|state)\b/.exec(inside)?.[1]
      if (word) {
        if (end - i > 6 || /[(=]/.test(inside)) throw no(i, `#[${word}] stands by itself`, { example: word === "kernel" ? EXAMPLE : STATE_EXAMPLE })
        // Something that the compiler knows, which changes nothing here.
        out.edits.push({ from: t[i]!.from, to: t[end]!.to, text: word === "kernel" ? "#[inline]" : "#[must_use]" })
      }
      marks.push({ name: word ?? /^\w*/.exec(inside)![0], at: i })
      i = end + 1
      continue
    }
    if (begins < 0) begins = i
    if (is(i, "pub")) { i += is(i + 1, "(") ? t[i + 1]!.other - i + 1 : 1; continue }
    const special = ["const", "async", "unsafe", "extern"].includes(t[i]!.text) && (is(i + 1, "fn") || (t[i + 1]?.kind === "text" && is(i + 2, "fn")) || ["async", "unsafe", "extern"].includes(t[i + 1]?.text ?? ""))
    if (special) {
      if (marks.some(m => m.name === "kernel")) throw no(i, `a kernel can't be ${t[i]!.text}`, { example: EXAMPLE })
      i++
      continue
    }

    const word = t[i]!.text
    const called = t[i + 1]?.text ?? ""
    const kernel = marks.find(m => m.name === "kernel")
    const state = marks.find(m => m.name === "state")
    if (kernel && word !== "fn") throw no(kernel.at, "#[kernel] belongs above a function", { example: EXAMPLE })
    if (state && word !== "struct") throw no(state.at, "#[state] belongs above a struct with named fields", { example: STATE_EXAMPLE })
    const item: Item = { name: plainName(called), line: line(i), about: commentOf(docs), state: !!state }
    // Where the thing ends: with its braces, or with a semicolon.
    let end = i
    const long = word === "const" || word === "static" || word === "type" || word === "use"
    while (end < t.length && !is(end, ";") && (long || !is(end, "{"))) end = t[end]!.other > end ? t[end]!.other + 1 : end + 1
    const body = is(end, "{") ? end : -1
    const close = body >= 0 ? t[body]!.other : Math.min(end, t.length - 1)

    if (word === "fn") {
      if (kernel) {
        if (is(i + 2, "<")) throw no(i, `the kernel ${called} takes types in <>, which a rule can't give`, { example: EXAMPLE })
        const given = params(i + 2)
        const arrow = t[i + 2]!.other + 1
        out.kernels.push({ ...item, params: given, gives: is(arrow, "-", ">") ? type(arrow + 2)[0] : null })
      }
    } else if (word === "struct") {
      const generic = is(i + 2, "<")
      out.structs.set(item.name, { ...item, generic, fields: body >= 0 ? fields(body) : null })
      if (body >= 0 && !generic && !marks.some(m => m.name === "repr")) out.edits.push({ from: t[begins]!.from, to: t[begins]!.from, text: "#[repr(C)] " })
    } else if (word === "enum") out.enums.set(item.name, { ...item, names: body >= 0 ? names(body) : null })
    else if (word === "type" && is(i + 2, "=")) out.aliases.set(item.name, type(i + 3)[0])
    else if (word === "const" && /^\d[\d_]*(?:usize)?$/.test(t[end - 1]?.text ?? "") && is(end - 2, "=")) out.numbers.set(item.name, Number(t[end - 1]!.text.replace(/_|usize/g, "")))
    else if (word === "mod" && body < 0) throw no(i, "the files of kernels/ find each other without this line", { example: `use crate::${called}::*;` })
    // It belongs to #[kernel], also in a file that uses nothing else of it.
    else if (word === "use" && is(i + 1, "ichor", ":", ":", "*")) out.edits.push({ from: t[begins]!.from, to: t[begins]!.from, text: "#[allow(unused_imports)] " })
    if (word === "static" || word === "thread_local") {
      const keeps = t.slice(i, close).find(x => x.kind === "word" && KEEPS.test(x.text))
      if (word === "thread_local" || keeps || is(i + 1, "mut")) throw no(i, "a kernel keeps nothing between two calls. What has to last goes into a #[state] struct", { example: STATE_EXAMPLE })
    }
    for (let k = i; k < close; k++) {
      if (t[k]!.kind === "word" && /^(e?print(ln)?|dbg)$/.test(t[k]!.text) && is(k + 1, "!")) throw no(k, `a kernel can't print. Return the value, and look at it with: ichor run 'return ${name}.step({ dt: 0.1 })'`)
      if (is(k, "#", "[") && /^(?:ichor::)?(kernel|state)\]/.test(t.slice(k + 2, k + 6).map(x => x.text).join(""))) throw no(k, "kernels and states stand at the top of a file, outside of any other braces", { example: EXAMPLE })
    }
    i = close + 1
    docs = []
    marks = []
    begins = -1
  }
  return out
}

// --- What the types are

const NUMBERS = ["f32", "f64", "u8", "i8", "u16", "i16", "u32", "i32", "usize"]
const BIG = ["u64", "i64", "isize"]
const IN_VALUES = [...NUMBERS, "bool", "String", "Vec3", "Quat", "Option<T>", "Vec<T>", "[T; 4]", "(A, B)", "a struct of kernels/ with named fields", "an enum of kernels/ without data"]
const IN_STATE = [...NUMBERS, ...BIG, "bool", "String", "Vec3", "Quat", "Rng", "Option<T>", "Vec<T>", "VecDeque<T>", "HashMap<K, V>", "BTreeMap<K, V>", "[T; 4]", "(A, B)", "a struct of kernels/ with named fields", "an enum of kernels/ without data"]
/** Where a type stands decides what it can be. */
type Use = "state" | "argument" | "result"

class Types {
  private readonly all: Map<string, Source>
  /** Structs and enums that cross over, by the file that has them. The Rust code around the kernels needs to know them. */
  readonly used = new Map<Source, Set<string>>()
  constructor(all: Map<string, Source>) { this.all = all }

  /** The file that has a struct, an enum or another name for a type, as one file means it. */
  private home(s: Source, name: string): Source | null {
    const has = (x: Source): boolean => x.structs.has(name) || x.enums.has(name) || x.aliases.has(name)
    if (has(s)) return s
    const others = [...this.all.values()].filter(has)
    return others.length === 1 ? others[0]! : null
  }

  of(s: Source, w: Spelled, use: Use, what: string, inside: readonly string[] = []): Type {
    const no = (why: string, more: { valid?: readonly string[]; example?: string } = {}): Refusal => new Refusal(why, { at: `${s.file}:${w.line}`, ...more })
    const next = (x: Spelled): Type => this.of(s, x, use, what, [...inside, ""])
    const strange = (): Refusal => no(`${what} can't be ${w.text}${use === "argument" ? ", since a rule can't give that" : use === "result" ? ", since a rule can't use that" : ", since it can't be saved"}`, { valid: use === "state" ? IN_STATE : IN_VALUES })
    if (w.ref && (use !== "argument" || inside.length)) throw no(`${what} can't be ${w.text}, which only borrows`, { example: w.name === "str" ? "String" : w.name === "[]" ? "Vec<T>" : w.text.replace(/^&\s*(mut\s+)?/, "") })
    if (w.name === "[]") { if (!w.ref) throw strange(); return { is: "list", of: next(w.of[0]!) } }
    if (w.name === "[;]") {
      const count = /^\d[\d_]*(usize)?$/.test(w.count) ? Number(w.count.replace(/_|usize/g, "")) : s.numbers.get(w.count)
      if (count === undefined) throw no(`the length of ${what} has to be a number, or a const that is one`, { example: "const SIDE: usize = 16;" })
      return { is: "array", of: next(w.of[0]!), count }
    }
    if (w.name === "()") {
      if (w.of.length > 4) throw no(`${what} has ${w.of.length} parts without names. Make it a struct`, { example: "pub struct Step { pub copies: Copies, pub stirred: f32 }" })
      return w.of.length ? { is: "tuple", of: w.of.map(next) } : { is: "nothing" }
    }
    const home = this.home(s, w.name)
    if (home) return this.own(s, home, w, use, what, inside)
    const [a, b] = w.of
    if (NUMBERS.includes(w.name) || (use === "state" && BIG.includes(w.name))) return { is: "number", of: w.name as Whole }
    if (BIG.includes(w.name)) throw no(`${what} can't be ${w.name}, since the numbers of a rule are exact only up to 2^53`, { valid: ["f64", "u32", "i32"] })
    switch (w.name) {
      case "bool": return { is: "bool" }
      case "String": return { is: "text" }
      case "str": if (w.ref) return { is: "text" }; break
      case "Vec3": return { is: "vec3" }
      case "Quat": return { is: "quat" }
      case "Rng":
        if (use === "state" || (use === "argument" && !inside.length)) return { is: "rng" }
        throw no(`${what} can't be random numbers. Keep them in a #[state] struct, or take them as an argument, which the engine fills in`, { example: "pub fn new(count: u32, mut rng: Rng) -> Swarm" })
      case "Copies":
        if (use === "result") return { is: "copies" }
        throw no(`${what} can't be Copies, which a kernel only returns. Use the places that they are made of`, { example: "Vec<Vec3>" })
      case "Option": if (a) return { is: "option", of: next(a) }; break
      case "Vec": if (a) return { is: "list", of: next(a) }; break
      case "VecDeque": if (a && use === "state") return { is: "list", of: next(a) }; break
      case "HashMap": case "BTreeMap": if (a && b && use === "state") return { is: "map", key: next(a), of: next(b) }; break
      case "Result": throw no(`${what} can't be a Result. Return an Option for what can be missing, and call panic! for a mistake`, { example: "Option<f32>" })
    }
    const known = [...this.all.values()].flatMap(x => [...x.structs.keys(), ...x.enums.keys()])
    const like = nearest(w.name, known).filter(n => n.toLowerCase() === w.name.toLowerCase())
    throw like.length ? no(`there is no ${w.name} in kernels/`, { valid: like }) : strange()
  }

  /** A struct or an enum of the game. */
  private own(s: Source, home: Source, w: Spelled, use: Use, what: string, inside: readonly string[]): Type {
    const no = (why: string, more: { valid?: readonly string[]; example?: string } = {}): Refusal => new Refusal(why, { at: `${s.file}:${w.line}`, ...more })
    const alias = home.aliases.get(w.name)
    if (alias) return this.of(home, { ...alias, ref: w.ref || alias.ref }, use, what, inside)
    const note = (): void => void (this.used.get(home) ?? this.used.set(home, new Set()).get(home)!).add(w.name)
    const e = home.enums.get(w.name)
    if (e) {
      if (!e.names?.length) throw no(`${what} can't be ${w.name}, since a rule only knows enums whose names hold nothing`, { example: `pub enum ${w.name} { Calm, Afraid }` })
      note()
      return { is: "names", name: w.name, names: e.names }
    }
    const d = home.structs.get(w.name)!
    if (d.generic || !d.fields) throw no(`${what} can't be ${w.name}, which ${d.generic ? "takes types in <>" : "has fields without names"}`, { example: `pub struct ${w.name} { pub at: Vec3 }` })
    if (inside.includes(w.name)) throw no(`${w.name} holds itself. Keep all of them in one Vec, and point to others by their number`, { example: `Vec<${w.name}>` })
    if (d.state && use !== "state") {
      if (inside.length) throw no(`the state ${w.name} can't be a part of something else here. Take or return it by itself`, { example: `pub fn new(count: u32, rng: Rng) -> ${w.name}` })
      return { is: "state", name: `${home.name}.${w.name}` }
    }
    note()
    return { is: "struct", name: w.name, fields: d.fields.map(f => [f.name, this.of(home, f.type, use, `${w.name}.${f.name}`, [...inside, w.name])]) }
  }

  /** All that a state holds, as one text. Two states with the same one have the same bytes. */
  shape(home: Source, name: string): string {
    const d = home.structs.get(name)!
    const w: Spelled = { ref: "", name, of: [], count: "", text: name, line: d.line }
    return shapeOf(this.of(home, w, "state", name))
  }
}

export function shapeOf(t: Type): string {
  switch (t.is) {
    case "number": return t.of
    case "option": return `${shapeOf(t.of)}?`
    case "list": return `[${shapeOf(t.of)}]`
    case "array": return `[${shapeOf(t.of)}; ${t.count}]`
    case "tuple": return `(${t.of.map(shapeOf).join(", ")})`
    case "map": return `{${shapeOf(t.key)}: ${shapeOf(t.of)}}`
    case "struct": return `{ ${t.fields.map(([n, x]) => `${n}: ${shapeOf(x)}`).join(", ")} }`
    case "names": return t.names.join(" | ")
    case "state": return t.name
    default: return t.is
  }
}

// --- What is written

/** The type of a value in a rule. Names of structs are those of the file's namespace. */
function inTypeScript(t: Type, file: string): string {
  switch (t.is) {
    case "number": return "number"
    case "bool": return "boolean"
    case "text": return "string"
    case "vec3": return 'import("ichor").Vec3'
    case "quat": return "readonly [x: number, y: number, z: number, w: number]"
    case "copies": return 'import("ichor").Copies'
    case "nothing": case "rng": return "void"
    case "option": return `${inTypeScript(t.of, file)} | null`
    case "list": case "array": { const of = inTypeScript(t.of, file); return `readonly ${/[ |]/.test(of) && !of.startsWith("import") ? `(${of})` : of}[]` }
    case "tuple": return `readonly [${t.of.map(x => inTypeScript(x, file)).join(", ")}]`
    case "map": return "never"
    case "state": return t.name
    case "struct": case "names": return `${file}.${t.name}`
  }
}
const comment = (about: string, before: string): string => (about ? `${before}/**${about.replace(/\*\//g, "* /").split("\n").map(l => ` ${l}`.trimEnd()).join(`\n${before} *`)} */\n` : "")
const quoted = (name: string): string => (name === "new" || name === "constructor" ? `"${name}"` : name)

/** Structs and enums that a type is made of, with those inside. */
function parts(t: Type, out: Map<string, Type>): void {
  if (t.is === "option" || t.is === "list" || t.is === "array") parts(t.of, out)
  if (t.is === "tuple") for (const x of t.of) parts(x, out)
  if (t.is === "names") out.set(t.name, t)
  if (t.is !== "struct" || out.has(t.name)) return
  out.set(t.name, t)
  for (const [, x] of t.fields) parts(x, out)
}

function typesOf(files: KernelFile[], all: Map<string, Source>): string {
  const out = ["// The engine writes this file from the Rust files in kernels/. Changes to it are lost.", 'declare module "kernels" {']
  const about = (name: string, field?: string): string => {
    for (const s of all.values()) {
      const d = s.structs.get(name)
      if (d) return field ? d.fields?.find(f => f.name === field)?.about ?? "" : d.about
      const e = s.enums.get(name)
      if (e) return e.about
    }
    return ""
  }
  for (const f of files) {
    const known = new Map<string, Type>()
    out.push(`${comment(f.about, "  ")}  export const ${f.name}: {`)
    for (const [name, s] of f.states) out.push(`${comment(s.about, "    ")}    readonly ${name}: ${f.name}.${name}`)
    for (const k of f.kernels) {
      for (const p of k.takes) parts(p.type, known)
      parts(k.gives, known)
      const states = k.takes.filter(p => p.type.is === "state")
      const others = k.takes.filter(p => p.type.is !== "state" && p.type.is !== "rng")
      const given = states.map(p => `${p.name}: ${inTypeScript(p.type, f.name)}`)
      if (others.length) given.push(`given${others.every(p => p.type.is === "option") ? "?" : ""}: { ${others.map(p => `readonly ${p.name}${p.type.is === "option" ? "?" : ""}: ${inTypeScript(p.type, f.name)}`).join("; ")} }`)
      out.push(`${comment(k.about, "    ")}    ${quoted(k.name)}(${given.join(", ")}): ${inTypeScript(k.gives, f.name)}`)
    }
    out.push("  }", `  export namespace ${f.name} {`)
    for (const name of f.states.keys()) out.push(`${comment(about(name), "    ")}    export type ${name} = { readonly kernel: "${f.name}.${name}" }`)
    for (const [name, t] of known) {
      if (t.is === "names") out.push(`${comment(about(name), "    ")}    export type ${name} = ${t.names.map(n => `"${n}"`).join(" | ")}`)
      if (t.is === "struct") out.push(`${comment(about(name), "    ")}    export type ${name} = {`, ...t.fields.map(([n, x]) => `${comment(about(name, n), "      ")}      readonly ${n}: ${inTypeScript(x, f.name)}`), "    }")
    }
    out.push("  }")
  }
  return `${out.join("\n")}\n}\n`
}

/** The type that holds what the kernel only borrows. */
const held = (w: Spelled): string => (w.name === "str" ? "String" : w.name === "[]" ? `Vec<${w.of[0]!.text}>` : w.text.replace(/^&\s*('\w+\s+)?(mut\s+)?/, ""))

/** The code around the kernels of a file, for behind its last line. */
function around(s: Source, file: KernelFile, used: Set<string>): string {
  const out: string[] = []
  for (const n of used) {
    const d = s.structs.get(n)
    if (d) out.push(`::ichor::ichor_struct!(${n} { ${d.fields!.map(f => `${f.name}: ${f.type.text}`).join(", ")} });`)
    const e = s.enums.get(n)
    if (e) out.push(`::ichor::ichor_names!(${n} { ${e.names!.map((x, i) => `${x} = ${i}`).join(", ")} } ${e.names![e.names!.length - 1]});`)
  }
  s.kernels.forEach((k, i) => {
    const takes = file.kernels[i]!.takes
    const lines = k.params.map((p, n) => `let mut a${n}: ${held(p.type)} = from.${takes[n]!.type.is === "state" ? "state" : "take"}();`)
    lines.push(`let made = super::${k.name}(${k.params.map((p, n) => `${p.type.ref ? `${p.type.ref} ` : ""}a${n}`).join(", ")});`)
    takes.forEach((p, n) => { if (p.changes) lines.push(`to.state(&a${n});`) })
    lines.push(file.kernels[i]!.gives.is === "state" ? "to.state(&made);" : "to.put(&made);")
    out.push(`pub fn kernel_${i}(from: &mut ::ichor::glue::In, to: &mut ::ichor::glue::Out) { ${lines.join(" ")} }`)
  })
  return `#[allow(warnings, clippy::all)] pub mod around_${file.name} { use super::*; ${out.join(" ")} }\n`
}

/** Words that no file can have as its name, in one language or the other. */
const TAKEN = new Set("ichor kernels as async await break class case catch const continue crate debugger default delete do dyn else enum export extends extern false finally fn for function if impl import in instanceof interface let loop match mod move mut new null package private protected pub public ref return self static std struct super switch this throw trait true try type typeof unsafe use var void where while with yield".split(" "))

/** Reads the files in kernels/, by their names there, and writes what belongs to them. */
export function readKernels(given: { name: string; text: string }[]): Written {
  const problems: Refusal[] = []
  const all = new Map<string, Source>()
  const attempt = (f: () => void): void => {
    try { f() } catch (e) {
      if (!(e instanceof Refusal)) throw e
      if (!problems.some(p => p.why === e.why && p.more.at === e.more.at)) problems.push(e)
    }
  }
  for (const { name, text } of given) attempt(() => {
    const at = `kernels/${name}`
    if (name === "Cargo.toml" || name === "Cargo.lock") throw new Refusal("kernels have no Cargo.toml: the engine calls the compiler itself, and there are no packages", { at })
    if (!name.endsWith(".rs")) throw new Refusal("kernels/ is for Rust files", { at, example: "kernels/moths.rs" })
    const short = name.slice(0, -3)
    if (!/^[a-z][a-z0-9_]*$/.test(short) || TAKEN.has(short)) throw new Refusal(`"${short}" can't be the name of a kernel file. Use small letters, digits and _, and no word of Rust or TypeScript`, { at, example: "kernels/moths.rs" })
    all.set(short, read(short, text))
  })

  const types = new Types(all)
  const files: KernelFile[] = []
  for (const [name, s] of all) {
    const f: KernelFile = { name, about: s.about, kernels: [], states: new Map() }
    for (const d of s.structs.values()) if (d.state) attempt(() => {
      if (!d.fields || d.generic) throw new Refusal("a #[state] struct has fields with names, and takes no types in <>", { at: `${s.file}:${d.line}`, example: STATE_EXAMPLE })
      f.states.set(d.name, { shape: types.shape(s, d.name), about: d.about })
    })
    for (const k of s.kernels) attempt(() => {
      if (f.states.has(k.name) || f.kernels.some(x => x.name === k.name)) throw new Refusal(`${name} has the name ${k.name} twice`, { at: `${s.file}:${k.line}` })
      const takes = k.params.map((p): Param => {
        const type = types.of(s, p.type, "argument", p.name)
        if (p.type.ref === "&mut" && type.is !== "state" && type.is !== "rng") throw new Refusal(`what ${k.name} changes in ${p.name} would be lost. Return it, or make it a #[state] struct`, { at: `${s.file}:${p.line}`, example: STATE_EXAMPLE })
        return { name: p.name, type, changes: type.is === "state" && p.type.ref === "&mut" }
      })
      f.kernels.push({ name: k.name, about: k.about, takes, gives: k.gives ? types.of(s, k.gives, "result", `what ${k.name} returns`) : { is: "nothing" } })
    })
    if (f.kernels.length || f.states.size) files.push(f)
  }
  if (problems.length) return { files, rust: [], types: "", problems }

  const rust: Written["rust"] = []
  const root = [...all.keys()].map(n => `#[forbid(unsafe_code)] mod ${n};`)
  root.push('#[unsafe(no_mangle)] pub extern "C" fn room(length: u32) -> u32 { ichor::glue::room(length) }')
  for (const [name, s] of all) {
    let text = s.text
    for (const e of [...s.edits].sort((a, b) => b.from - a.from)) text = text.slice(0, e.from) + e.text + text.slice(e.to)
    const f = files.find(x => x.name === name)
    if (f) {
      text = `${text}${text.endsWith("\n") ? "" : "\n"}${around(s, f, types.used.get(s) ?? new Set())}`
      f.kernels.forEach((k, i) => root.push(`#[unsafe(export_name = "${name}.${k.name}")] pub extern "C" fn ${name}_${i}(at: u32, length: u32) -> u64 { ichor::glue::call(at, length, ${name}::around_${name}::kernel_${i}) }`))
    }
    rust.push({ name: `${name}.rs`, text })
  }
  return { files, rust: [{ name: "root.rs", text: `${root.join("\n")}\n` }, ...rust], types: typesOf(files, all), problems }
}

// --- What the compiler says

interface Span { file_name: string; line_start: number; line_end: number; column_start: number; column_end: number; is_primary: boolean; label: string | null; suggested_replacement: string | null; text: { text: string }[] }
interface Diagnostic { message: string; level: string; spans: Span[]; children: { message: string; level: string; spans: Span[] }[] }

/** Mistakes that rustc or clippy found, out of its lines of JSON. */
export function explainRust(text: string): Refusal[] {
  const out: Refusal[] = []
  for (const line of text.split("\n")) {
    if (!line.startsWith("{")) continue
    const d = JSON.parse(line) as Diagnostic
    if ((d.level !== "error" && d.level !== "warning") || !d.message || /^aborting due to|^\d+ warnings? emitted/.test(d.message)) continue
    const main = d.spans.find(s => s.is_primary) ?? d.spans[0]
    const labels = [...new Set(d.spans.filter(s => s.label && s.line_start === main?.line_start).map(s => s.label!))].filter(l => !d.message.includes(l))
    const help = d.children.filter(c => c.level === "help")
    const fix = [...help.flatMap(c => c.spans), ...d.spans].find(s => s.suggested_replacement !== null && s.line_start === s.line_end && s.text[0])
    const fixed = fix ? `${fix.text[0]!.text.slice(0, fix.column_start - 1)}${fix.suggested_replacement}${fix.text[0]!.text.slice(fix.column_end - 1)}`.replace("#[repr(C)] ", "").trim() : null
    // Without a line to show, the advice itself helps.
    const advice = fixed ? [] : help.map(c => c.message).filter(m => !/^(for further information|to override|the (following|trait) |`.*` implements trait)|missing a crate/.test(m))
    if (/unlinked crate/.test(labels.join())) advice.push("Kernels have std and ichor, and there are no packages")
    const at = main ? `${main.file_name.replace(/\\/g, "/")}:${main.line_start}` : null
    const why = [d.message, ...labels].join(": ")
    if (out.some(o => o.why === why && o.more.at === at)) continue
    out.push(new Refusal([why, ...advice.slice(0, 2)].join(". "), { ...(at ? { at } : {}), ...(fixed ? { example: fixed } : {}) }))
  }
  return out
}
