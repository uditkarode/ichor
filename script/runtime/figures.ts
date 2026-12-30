/** What the files of the figures say about the bodies of people. */
import type { Files } from "./defs.js"
import type { Library } from "./library.js"
import { Refusal } from "./refusal.js"

/** Meters from the ground to the top of the head and to the eyes. Those who are only made to sit have clothes that tear when they stand. */
export interface PersonBody { person: string; height: number; eyes: number; sits: boolean }

/** The body of those who have no figure. */
export const ANYBODY = { height: 1.8, eyes: 1.64 }
/** How high the eyes are of someone who keeps low, sits or lies, as a part of how high they are when they stand. */
export const EYES_LOW = 1.05 / 1.64
export const EYES_SITTING = 1.2 / 1.64
export const EYES_LYING = 0.2 / 1.64

/** How high someone with this figure and their eyes are when they stand. */
export function builtAs(files: Files, figure: string | null | undefined): { height: number; eyes: number } {
  const animal = figure ? files.animals?.[figure] : undefined
  if (animal) return { height: Math.max(animal.tall, animal.eyes), eyes: animal.eyes }
  return (figure ? files.people?.[figure] : undefined) ?? ANYBODY
}

/** What is wrong with the figures that a game names. */
export function wrongFigures(files: Files, library: Library): Refusal[] {
  const out: Refusal[] = []
  const named = [...[...files.characters].map(([name, c]) => [`kinds/${name}.ts`, c.figure] as const), ["game.ts", files.game.player?.figure] as const]
  for (const [at, figure] of named) if (figure && figure in library.broken) out.push(new Refusal(`the figure ${figure} can't be used: ${library.broken[figure]}`, { at }))
  const own = files.game.player?.figure
  if (own && library.people[own]?.sits) out.push(new Refusal(`the clothes of ${own} were made for sitting, and the player stands and walks`, { at: "game.ts", valid: Object.keys(library.people).filter(f => !library.people[f]!.sits) }))
  return out
}
