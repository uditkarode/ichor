/** The sound files in a game's assets/. */
import type { Files } from "./defs.js"
import { Refusal } from "./refusal.js"
import { SOUNDS } from "./sounds.js"

/** A sound file in assets/, as the engine measured it: its decibels a meter away, and why it can't be played, or an empty text. */
export interface Recording { name: string; file: string; seconds: number; level: number; why: string }

/** Makes the sound files known to a game, beside the sounds of the engine. Returns what is wrong with them. */
export function takeSounds(files: Files, recordings: readonly Recording[]): Refusal[] {
  const out: Refusal[] = []
  for (const [name, level] of Object.entries(SOUNDS)) files.sounds.set(name, level)
  for (const r of recordings) {
    const at = `assets/${r.file}`
    if (r.why) out.push(new Refusal(`the sound ${r.file} can't be played: ${r.why}`, { at }))
    else if (!/^\w+$/.test(r.name)) out.push(new Refusal(`the name of the sound ${r.file} has more than letters, numbers and _ in it`, { at, example: `assets/${r.name.replace(/\W+/g, "_")}${r.file.slice(r.name.length)}` }))
    else if (r.name in SOUNDS) out.push(new Refusal(`the engine has a sound with the name ${r.name} already`, { at, example: `assets/my_${r.file}` }))
    else if (files.recordings.has(r.name)) out.push(new Refusal(`two sound files have the name ${r.name}`, { at }))
    // A file that is refused has its name too, so that rules with it are no mistakes of their own.
    files.sounds.set(r.name, r.level)
    files.recordings.set(r.name, r)
  }
  return out
}
