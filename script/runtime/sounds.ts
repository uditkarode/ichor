/** Sounds that a game can make, with their level in decibels a meter away. A voice has 60. pkg/sound/named.blood makes them. */
export const SOUNDS: Record<string, number> = {
  steps: 45, door: 56, lock: 45, knock: 62, thud: 58, wood: 58, metal: 66, glass: 74, crash: 84, paper: 38, coins: 48, click: 42,
  drawer: 50, switch: 44, voice: 60, shout: 80, whistle: 82, bell: 78, alarm: 95, splash: 60, engine: 72, pop: 66, whoosh: 50,
  beep: 62, buzz: 62, chime: 62, heartbeat: 40, phone: 74, tick: 40, horn: 100, bang: 110,
  bark: 84, howl: 82, motor: 70, tires: 62, skid: 80, whisper: 40,
}
/** How loud something has to be to be made out over the street. */
export const FAINT = 30
/** Decibels from there to where it can't be missed. */
export const CLEAR = 40
/** So many decibels quieter than what goes on around someone, a sound can still be made out. A quiet evening has less than 38, and covers nothing. */
export const COVERS = 8
