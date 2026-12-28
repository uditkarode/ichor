import type { Scene } from "../runtime/areas.js"
import { bistro } from "./bistro.js"
import { honore } from "./honore.js"

/** The scenes that a place can name as its `base`. */
export const scenes: Readonly<Record<string, Scene>> = { honore, bistro }
