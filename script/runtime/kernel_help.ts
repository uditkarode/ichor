/** What `ichor help kernels` tells: how kernels work, a game that has one, and what Rust code can use of the engine. */

/** The public functions of script/kernels/ichor.rs with their comments, up to its last part, which is for the engine. */
function crate(text: string): string[] {
  const out: string[] = []
  let of = ""
  let docs: string[] = []
  for (const line of text.slice(0, text.search(/^\/\/ -{20}/m)).split("\n")) {
    const l = line.trim()
    const doc = /^\/\/\/ ?(.*)$/.exec(l)
    if (doc) { docs.push(doc[1]!); continue }
    if (l.startsWith("#[")) continue
    of = /^impl (\w+) \{/.exec(line)?.[1] ?? (line === "}" ? "" : of)
    const m = /^pub (?:const fn|fn|const|struct) (.*?)(?: \{| = .*|;)?$/.exec(l)
    if (m && !(l.startsWith("pub const") && docs.length === 0 && /ZERO|UP/.test(l) && !of)) out.push(`${of && !l.startsWith("pub struct") ? `${of}::` : ""}${m[1]!.replace(/ \{.*$/, "")}${docs.length ? `: ${docs.join(" ")}` : ""}`)
    docs = []
  }
  return out
}

export function kernelHelp(word: string, files: Record<string, string>): object | null {
  if (!/^kernels?$/i.test(word.trim())) return null
  const { "ichor.rs": engine = "", ...example } = files
  return {
    ok: true,
    about: "A kernel is a Rust function for work on many numbers, such as twenty thousand moths in every tick. Rules call it with values and get values back. It has nothing else: no world, no clock, no files. Rules that are fast enough stay in TypeScript.",
    how: [
      "Each file kernels/NAME.rs has `use ichor::*;` and functions with #[kernel]. Rules import NAME from \"kernels\". `ichor try` compiles the files and writes their types to out/kernels.d.ts.",
      "All arguments go into one object, by their names. f32, u32 and the like are numbers, Vec3 is a place, Vec<T> and &[T] are lists, Option<T> can be null, and structs with named fields are objects. The engine fills in an argument of the type Rng.",
      "What has to last from call to call goes into a struct with #[state], which rules keep in their state and give back as the first argument. It is saved and loaded with the game. When its fields change while the game runs, it is made again with the kernel that made it.",
      "Copies are many places for one model. self.show(copies, { model }) draws them until the next show with that model.",
      "A call that panics or does not end changes nothing. The mistake names the line in Rust and in the rule, and a file: `ichor run replay=FILE` runs the same call again. `ichor run 'return NAME.function({ ... })'` tries a kernel by itself.",
      "There are no packages, no unsafe code, no globals and no print. Loops over iter().zip() are faster than those over indices.",
    ],
    example, engine: crate(engine),
  }
}
