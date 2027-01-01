/**
 * What a game is written against. Lengths are in meters, times in seconds, angles in degrees clockwise from north.
 * x is east, y is up and z is south, so north is -z.
 *
 * Every function of a game gets one object. Take out of it what you need: `({ self, by, world }) => ...`.
 */
declare module "ichor" {
  // ---------------------------------------------------------------------------------------------------------------
  // Names. The engine fills these in from the files of the game, so a wrong name is a type error that lists the right ones.

  /** Kinds of things and characters, from kinds/. The file name is the name. */
  export interface Kinds {}
  /** Named things of all places, with their kind. */
  export interface Things {}
  /** Kinds that say with `most` how many of them rules can spawn. */
  export interface Spawns {}
  /** Areas of all places and of their base scenes, with the names of their spots. */
  export interface Areas {}
  /** Surfaces of base scenes to put things on, such as "bar.counter". */
  export interface Surfaces {}
  export interface Scenery {}
  /** Models, from assets/ and from the library. */
  export interface Models {}
  /** Materials of the game, from assets/. */
  export interface Materials {}
  /** Figures that a character can have: those of the library, and those that `ichor add character FILE game=FOLDER name=NAME` made out of a model for this game. */
  /** Clips of the animals that the game can use, which the engine fills in. */
  export interface AnimalClips {}
  export interface Figures {}
  /** Garments of the library, and those of the game in assets/clothes/NAME/NAME.garment.json. `ichor help patterns` tells how to write one. */
  export interface Garments {}
  /** The places that the files of these garments name for whoever holds them, under `grips`. */
  export interface GarmentGrips {}
  /** Movements that `ichor add clip FILE game=FOLDER name=NAME` made for this game, for `act` and `stance`. */
  export interface Clips {}
  export interface Places {}
  export interface ModalScreens {}
  export type ScreenName = keyof ModalScreens & string
  export interface Bases {}
  /** Sounds of the engine, and those of files in assets/. */
  export interface Sounds {}
  /** Cutscenes, from cutscenes/, and dialogues, from dialogues/. */
  export interface Cutscenes {}
  export interface Dialogues {}
  /** Sound files of the game: assets/NAME.wav, assets/NAME.ogg (Vorbis) or assets/NAME.mp3. */
  export interface Recordings {}
  /** What game.ts gives to `game`. */
  export interface Shared {}
  /** Languages of the game, from texts/. */
  export interface Languages {}
  /** The file in texts/ that uses `texts`. */
  export interface TextFile {}

  /** The name of a file in kinds/, or of a model, which then only stands there. `ichor help models` lists those of the library. */
  export type KindName = keyof Kinds & string
  /** A kind that rules can spawn, because its file says `most`. */
  export type SpawnedKind = keyof Spawns
  /** A name on the left side of `things` in a place: "safe" for `safe: put("safe", { ... })`. */
  export type ThingName = keyof Things & string
  /** A room or a zone from `areas` of a place, or an area of its base. `ichor help honore` lists those of a base. */
  export type AreaName = keyof Areas & string
  /** What stands in a base and can be taken away, such as "square.trees" or "square.lamp_post_2": see `without` of a place. */
  export type SceneryName = keyof Scenery & string
  /** A counter or a table top of a base that things can go on, such as "bar.counter". `ichor help honore` lists them. */
  export type SurfaceName = keyof Surfaces & string
  /** A file in assets/ that exports a model, or a model of the library. */
  export type ModelName = keyof Models & string
  /** Someone's looks. `ichor help figures` lists them. */
  export type FigureName = keyof Figures & string
  /** Something to wear made of cloth, of the library or out of the game's assets/clothes. `ichor help clothes` lists them. */
  export type GarmentName = keyof Garments & string
  /** A place to hold a garment at, such as "collar", as its file names it. `ichor help clothes` lists those of each garment. */
  export type GripName = keyof GarmentGrips & string
  /** A garment that someone wears. `dye` is its color, that of its file by default, and `tucked` whether the lower edge of a shirt is in
   * the trousers or the skirt that is worn with it, whose file has `takes_in: true`. */
  export interface Worn {
    readonly garment: GarmentName
    readonly dye?: Color
    readonly tucked?: boolean
    /** What of it is open or closed other than its file says: `{ garment: "jacket", fastened: { chest: false } }`. It is put on like that, and what someone wears
     * already opens at once and closes where the two halves are together. For a thing its pose says this. */
    readonly fastened?: Fastened
    /** The thing of the place that it is, for a garment that was put on as one. */
    readonly thing?: ThingName
    /** They got into it by themselves, as with grips at their hands, so it goes on as it lies on them now: `{ garment: "jacket", thing: "coat", as_it_is: true }`. */
    readonly as_it_is?: boolean
  }
  /** Buttons, zips and the like by their names: true or false, and for a zip also how much of it is closed, from 0 to 1. */
  export type Fastened = Readonly<Record<string, number | boolean>>
  /** Something to wear: a garment that is made for them, or a thing of the place whose model is a garment. */
  export type Wear = GarmentName | Worn | Thing
  /** Clothes that someone has on together, from the skin outwards. A thing that is a garment is in it by its kind: `["jeans", "tee", { kind: "coat" }]`. */
  export type Outfit = readonly (GarmentName | { readonly garment: GarmentName; readonly tucked?: boolean } | { readonly kind: KindName })[]
  /** Every choice of some of these, for clothes that the player picks: 3 outfits with 2 garments, 7 with 3, and 255 with 8, which are the most. `ichor pack`
   * works all of them out, which takes some seconds for each. */
  export interface AnyOf { readonly any: Outfit }
  /** A movement of the game's own, made with `ichor add clip`. */
  export type ClipName = keyof Clips & string
  /** The name of a file in places/. */
  export type PlaceName = keyof Places & string
  export type BaseName = keyof Bases & string
  /** `ichor help sounds` lists them. */
  export type SoundName = keyof Sounds & string
  export type CutsceneName = keyof Cutscenes & string
  export type DialogueName = keyof Dialogues & string
  export type RecordingName = keyof Recordings & string
  /** An area, or a spot in it such as "office.door". Every area has the spots middle, north, east, south and west. */
  export type Spot = { [A in AreaName]: A | `${A}.${Areas[A] & string}` }[AreaName]

  export type Vec3 = readonly [x: number, y: number, z: number]
  export type Color = `#${string}`
  export type Direction = "north" | "east" | "south" | "west"

  /** What state can be made of: plain data, so that it can be saved, printed and compared. */
  export type Data = string | number | boolean | null | readonly Data[] | { readonly [key: string]: Data }
  type Same<A, B> = (<T>() => T extends A ? 1 : 2) extends (<T>() => T extends B ? 1 : 2) ? true : false
  /** The type of a first value for what comes after it: any number for 0, any text for "", and lists that get longer. What has a type of its own, as in `[] as string[]`, keeps it. */
  type Wide<T> = [T] extends [string] ? (true extends IsUnion<T> ? T : Color extends T ? T : string)
    : T extends boolean ? boolean : T extends number ? number
    : T extends { readonly kernel: string } ? T
    : T extends readonly unknown[] ? (number extends T["length"] ? T : T extends readonly [number, number, number] ? Vec3 : WideItem<T[number]>[])
    : T extends object ? (Same<T, { -readonly [K in keyof T]: T[K] }> extends true ? T : { -readonly [K in keyof T]: Wide<T[K]> })
    : T
  type WideItem<T> = T extends string ? string : Wide<T>
  type IsUnion<T, U = T> = T extends unknown ? ([U] extends [T] ? false : true) : never
  type State<S> = { -readonly [K in keyof S]: Wide<S[K]> }
  type StateOf<K extends KindName> = Kinds[K] extends Kind<infer S> ? S : Kinds[K] extends CharacterKind<infer S> ? S : never
  type ThingOf<K extends KindName> = { readonly kind: K } & (Kinds[K] extends CharacterKind<infer S> ? Character<S> : Kinds[K] extends Kind<infer S> ? Thing<S> : never)
  type SharedState = Shared extends { readonly game: Game<infer S> } ? S : {}

  // ---------------------------------------------------------------------------------------------------------------
  // The game

  /**
   * The game itself, the default export of game.ts.
   * @example
   * export default game({ title: "The Archive", first: "hall", state: { alarm: false } })
   */
  export function game<const S extends Record<string, Data> = {}>(def: GameDef<S>): Game<State<S>>
  export interface Game<S> { readonly game: S }
  /**
   * Game shaders run on the GPU before the interface. Use the file stem in shaders/ and supply .h for both backends,
   * .slang for Vulkan or .metal for Metal. See docs/game-rendering.md for the full shader interface.
   * @example
   * import { game, rendering } from "ichor"
   * const style = rendering({ passes: [{ name: "finish", shader: "finish", inputs: ["color"], output: "display" }] })
   * export default game({ title: "Home", first: "home", rendering: style })
   * // shaders/finish.h
   * float4 paint(FRAME, float2 uv) { return tex_clamp(F.in_color, uv); }
   */
  export function rendering(def: Rendering): Rendering
  export interface Rendering extends RenderPlan {
    /** Up to 64 named float defaults. world.render.set updates F.param_name without compiling a shader. */
    parameters?: Readonly<Record<string, number>>
    /** Named offscreen scene cameras. A material shader can sample F.capture_NAME. */
    captures?: Readonly<Record<string, Capture>>
    /** Texture names mapped to PNG filenames in assets/. List the name among a pass's inputs. */
    textures?: Readonly<Record<string, string>>
    /** Complete replacement plans for the corresponding renderer. */
    raster?: RenderPlan & {
      vertex?: string
      /** File defining game_surface to supply linear surface color directly.
       * Replaces built-in lighting, shadows, material and lighting hooks. */
      surface?: string
    }
    traced?: RenderPlan
  }
  export interface RenderPlan {
    /** File defining game_material to edit the normal, diffuse, specular and roughness before lighting. */
    material?: string
    /** File defining game_lighting to style the combined surface light. */
    lighting?: string
    /** File defining game_environment for the visible sky. */
    environment?: string
    passes?: readonly RenderPass[]
  }
  export interface RenderPass {
    name: string
    /** File stem inside shaders/. Native code is trusted, just like engine shaders. */
    shader: string
    /** color, depth, world, instance, material, a pass name, or previous_name for history.
     * Tracing also supplies normal, motion, hdr and albedo. */
    inputs: readonly string[]
    /** Define void compute(FRAME, uint2 px) and write F.target directly instead of returning a color. */
    compute?: boolean
    /** Optional uint buffer for a compute pass. Write F.words and read it in a later pass as F.words_name. */
    words?: number
    /** Fraction of display width and height, in (0,1]. Defaults to 1. */
    scale?: number
    /** Exactly one pass writes the full display before the interface. */
    output?: "display"
  }
  /**
   * Optional client for an Ichor Blood server. Each connection has one peer number. A game can associate any local
   * participants, objects or other data with it. For shared-device play, input.gamepads and input.keyboard work offline.
   * Open connections from live game callbacks. See Multiplayer for operations and MultiplayerEvent for game.network.
   * Use bitWriter and bitReader to pack binary fields compatible with Blood.
   * Build the dedicated Blood host with `blood build ichor.host.main --release -o build/ichor-host`.
   * To use a custom Blood server for host and hostTLS, pass server=PROGRAM to ichor play or ichor pack.
   * Use `ichor local help` to launch independent clients, inspect their views and run a headless scenario.
   * During development use `ichor do help emulate` to simulate network conditions on one client without changing game code.
   * Use hostTLS and joinTLS for encrypted play. See pkg/multiplayer/README.md for server code and limits.
   * @example
   * import { multiplayer } from "ichor"
   * // Inside the definition passed to game(...)
   * start() { multiplayer.joinTLS("192.0.2.1:9000", { serverName: "play.example.org" }, "my-game/1") }
   */
  export const multiplayer: Multiplayer
  /** A JSON value or an exact range of bytes. Empty buffers are valid messages. */
  export type MultiplayerPayload = Data | Uint8Array | ArrayBuffer
  /**
   * Pack a binary payload for any transport, least significant bit first. No headers.
   * The byte limit defaults to 16 MiB. Invalid values or capacity overflow throw before writing the field.
   * @example
   * import { bitWriter, multiplayer } from "ichor"
   * const bytes = bitWriter().uint(7, 4).quantized(0.42, 0, 1, 12).finish()
   * multiplayer.send(bytes)
   */
  export function bitWriter(maxBytes?: number): BitWriter
  export interface BitWriter {
    /** Bits written so far, excluding final padding. */
    readonly bitLength: number
    flag(value: boolean): BitWriter
    /** Unsigned integer in 1 through 53 bits. Out-of-range and fractional inputs throw. */
    uint(value: number, bits: number): BitWriter
    /** Signed two's complement integer in 1 through 53 bits. */
    sint(value: number, bits: number): BitWriter
    /** Round a finite value in [low, high] to the nearest of 2^bits levels, ties upward.
     * Choose 1 through 32 bits. The maximum error is (high-low)/(2*(2^bits-1)) plus floating-point rounding.
     * The span must be positive and finite. Out-of-range values throw. */
    quantized(value: number, low: number, high: number, bits: number): BitWriter
    /** A copy, zero-padded in the high bits of the last byte. */
    finish(): Uint8Array
  }
  /** Read the same fields in the same order. Pass the exact bit count if known to exclude padding.
   * Truncated or malformed input throws RangeError. Catch it and discard the malformed message.
   * Call finish before using the result. Keep the input unchanged while reading. */
  export function bitReader(bytes: Uint8Array | ArrayBuffer, bitLength?: number): BitReader
  export interface BitReader {
    /** Unread bits, including final padding when no exact bit length was supplied. */
    readonly remaining: number
    flag(): boolean
    uint(bits: number): number
    sint(bits: number): number
    quantized(low: number, high: number, bits: number): number
    /** Reject extra data or nonzero padding. With an exact length, every specified bit must have been read. */
    finish(): void
  }
  /** Negotiated at connection time. A required capability can still be blocked on the network. */
  export interface MultiplayerOptions {
    /** Opt into sequenced UDP updates, encrypted with DTLS in secure sessions. "required" rejects an incompatible server. */
    readonly datagrams?: boolean | "required"
    /** Optional maximum seconds to hold an incoming update for a stalled game. Only the newest per sender and stream waits. */
    readonly maxUpdateAge?: number
    /** Application-defined join data, also reused on reconnect unless replaced. Use TLS for secrets. */
    readonly credentials?: Data
  }
  /** Independent stream IDs range from 0 to 65535. Priority schedules queued work across streams. */
  export interface SendOptions {
    readonly stream?: number
    readonly priority?: "urgent" | "normal" | "background"
    /** Optional nonnegative safe integer copied to event.sequence on a local asynchronous error. */
    readonly tag?: number
  }
  export interface UpdateOptions extends SendOptions {
    /** Seconds of useful life in local queues. Defaults to 0.1. */
    readonly lifetime?: number
  }
  /** All clock values are monotonic seconds. An estimate expires after ten seconds without a fresh sample. */
  export interface MultiplayerClock {
    readonly local: number
    readonly remote: number
    readonly uncertainty: number
    readonly drift: number
  }
  /** The initial record count is an estimate while the world keeps changing. */
  export interface MultiplayerProgress {
    readonly resumed: boolean
    readonly total: number
    readonly applied: number
    readonly bytes: number
  }
  /** Cumulative frame measurements on one stream. Datagrams count individual updates. */
  export interface MultiplayerStream {
    readonly stream: number
    readonly bytes: number
    readonly frames: number
    readonly datagrams: number
    readonly received_bytes: number
    readonly received_frames: number
    readonly received_datagrams: number
    readonly replaced: number
    readonly expired: number
    readonly stale: number
    readonly refused: number
  }
  /** Backlog between the network and game. Counts reset on a session change. */
  export interface MultiplayerQueue {
    /** Estimated memory in the reliable queue, including decoded JSON. */
    readonly queued: number
    /** Estimated bytes in the independent queue of replaceable updates. */
    readonly update_bytes: number
    /** Updates evicted to stay within the game queue budget. */
    readonly overflow: number
    /** Updates from an absent or superseded session. */
    readonly stale: number
    readonly events: number
    readonly replaced: number
    readonly expired: number
    /** Polls that withheld stream reads to let the game catch up. */
    readonly paused_polls: number
    /** Longest wait for game pickup and most recent outbound command delay, in seconds. */
    readonly max_wait: number
    readonly command_delay: number
  }
  /** Sampled connection statistics. Times are seconds, sizes in bytes, packet loss a fraction from 0 to 1. */
  export interface MultiplayerStats {
    readonly connected: boolean
    readonly synchronizing: boolean
    readonly secure: boolean
    readonly datagrams: boolean
    readonly mtu: number
    /** Negotiated frame and reconstructed state batch limits include their headers. Zero during setup. */
    readonly message_limit: number
    readonly state_batch_limit: number
    /** Shared byte and concurrency limits for transfers in each direction. */
    readonly transfer_limit: number
    readonly transfer_slots: number
    readonly rtt: number
    readonly jitter: number
    readonly loss: number
    readonly read: number
    readonly written: number
    /** The UDP portion of socket traffic, including protocol overhead. */
    readonly datagram_read: number
    readonly datagram_written: number
    /** Round trip from packet feedback, zero before acknowledgement. Window and outstanding sizes are bytes. */
    readonly datagram_rtt: number
    readonly datagram_window: number
    readonly datagram_in_flight: number
    readonly queued: number
    readonly peak: number
    readonly waiting: number
    /** Seconds since the stream socket stopped accepting writes, zero while progressing. */
    readonly write_blocked: number
    readonly queue_p99: number
    readonly queue_max: number
    readonly queue_samples: number
    /** Last complete batch in the client's native view. The game may still have queued events to apply. */
    readonly state_checkpoint: number
    /** Incomplete batches withdrawn after a visibility change. */
    readonly state_withdrawn: number
    /** State packets received via UDP, separate from disposable updates. */
    readonly state_datagrams: number
    /** Records sent reliably after a missing packet receipt. Server-side only. */
    readonly state_repairs: number
    /** Server-side counters. These are zero on a client. */
    readonly state_waiting: number
    readonly state_in_flight: number
    readonly state_confirmed: number
    /** Records received during catch-up, total framed state bytes, patches and bytes saved. */
    readonly snapshots: number
    readonly state_bytes: number
    readonly deltas: number
    readonly saved: number
    readonly refused: number
    /** Unreliable updates sent and received. */
    readonly sent: number
    readonly received: number
    readonly replaced: number
    readonly expired: number
    readonly stale: number
    readonly invalid: number
    readonly lost: number
    readonly throttled: number
    readonly read_limited: number
    readonly last_poll: number
    readonly max_poll_gap: number
  }
  /** One live client. A Blood server decides how to process requests. Sending reports admission to a local queue.
   * Check error and disconnected events for later failures. A successful enqueue cannot guarantee remote delivery. */
  export interface Multiplayer {
    /** False outside live play, including tests and replays. */
    readonly available: boolean
    readonly status: "offline" | "connecting" | "connected" | "disconnected"
    /** This client's ID. Zero identifies the server in incoming data. */
    readonly peer: number
    readonly peers: readonly number[]
    /** The requested address, updated with the assigned port when hosting on port zero. */
    readonly address: string
    readonly hosting: boolean
    /** Private invite to share securely after hostTLS reaches ready. Empty on other clients and outside live play. */
    readonly invite: string
    /** Start a TLS 1.3 host with a temporary certificate and connect locally. Share the address and invite privately. */
    hostTLS(address: string, protocol?: string, options?: MultiplayerOptions): boolean
    /** Verify the hostname or IP in the address against system trust. Supply an explicit certificate name or hostTLS invite when needed. */
    joinTLS(address: string, trust?: { serverName?: string; invite?: never } | { invite: string; serverName?: never }, protocol?: string, options?: MultiplayerOptions): boolean
    /** Start a plain TCP Blood listener on an IP and port. All credentials and data travel in plaintext. */
    host(address: string, protocol?: string, options?: MultiplayerOptions): boolean
    /** Connect without encryption to a hostname, IPv4 or bracketed IPv6 address with a port. A join leaves the previous session. */
    join(address: string, protocol?: string, options?: MultiplayerOptions): boolean
    /** Resume the same peer during the grace period. Supply new credentials if needed. Wait for ready again. */
    reconnect(credentials?: Data): boolean
    /** Cancel setup, drop queued work, leave and stop any local host. Departure notification is best effort. */
    leave(): void
    /** Send a reliable message. The built-in server forwards to the target, or by default all other peers. */
    send(data: MultiplayerPayload, target?: number, options?: SendOptions): boolean
    /** Send a replaceable update. Returns false without a usable datagram path. Newer updates supersede older ones on a stream. */
    update(data: MultiplayerPayload, target?: number, options?: UpdateOptions): boolean
    /** Queue a large reliable send. Returns a local transfer ID or false. Use a separate stream for urgent messages. */
    transfer(data: ArrayBuffer | Uint8Array, target?: number, stream?: number): number | false
    /** Request cancellation of the unsent remainder. A late cancellation produces an error with the transfer ID. */
    cancel(id: number): boolean
    /** Request a retained value. The forwarding host scopes it by sender, target and key.
     * The request is reliable. With datagram enabled the host can send later versions by UDP,
     * repairing missing final values or removals reliably. Returns false if the option was not negotiated. */
    publish(key: string, data: MultiplayerPayload, target?: number, options?: { datagram?: boolean }): boolean
    remove(key: string, target?: number): boolean
    /** A current JSON value or Uint8Array, or undefined. Owner and target default to public server state.
     * Treat values from the network as read-only. A positive target identifies a separate private record. */
    get(key: string, peer?: number, target?: number): Data | Uint8Array | undefined
    /** Current visible data. Catch-up becomes visible at ready, and whole batches are installed before callbacks. */
    readonly states: readonly MultiplayerEvent[]
    readonly progress: MultiplayerProgress | null
    /** Local network time at the current tick. Zero before the first network sample. */
    readonly now: number
    /** Estimated server time, uncertainty and drift at this tick. Null before synchronization or after disconnect. */
    readonly clock: MultiplayerClock | null
    /** The last sample remains available on a network disconnect until a new attempt or leave. */
    readonly stats: MultiplayerStats | null
    readonly gameQueue: MultiplayerQueue | null
    readonly streams: readonly MultiplayerStream[]
    /** True when the session negotiated datagrams, even if the network blocks them. */
    readonly supportsDatagrams: boolean
    /** The server can replicate state over datagrams, with reliable fallback per recipient. */
    readonly supportsDatagramState: boolean
    /** Current usable payload bytes for update, or zero while unavailable. Watch transport events for changes. */
    readonly maxDatagramBytes: number
  }
  /** sync starts catch-up, including when a live batch outgrows its budget or loses visibility during delivery.
   * Wait for ready to access the complete view. Later changes from one batch are applied together. */
  export interface MultiplayerEvent {
    readonly kind: "sync" | "ready" | "join" | "disconnect" | "resume" | "leave" | "message" | "update" | "state" | "remove" | "transfer" | "cancel" | "transport" | "disconnected" | "error"
    readonly peer: number
    readonly target: number
    /** State name, address on ready, fresh or resume on sync, transport status, or failure reason. */
    readonly key: string
    /** JSON payload. Null for a binary event. */
    readonly data: Data
    readonly binary: boolean
    /** True for an update, state or removal delivered by datagram. */
    readonly datagram: boolean
    /** Raw payload including an empty Uint8Array, or null for a JSON event. */
    readonly bytes: Uint8Array | null
    readonly stream: number
    readonly priority: 0 | 1 | 2
    /** Update sequence, record revision, transfer ID, initial record count on sync, or usable payload bytes on transport. */
    readonly sequence: number
    /** Groups related state changes. Orders state only within a connection's view. */
    readonly batch: number
    /** Monotonic seconds on the sender's clock, as claimed by that sender. */
    readonly sent: number
    /** When the server received the request or created the event, on its own clock. */
    readonly server: number
    /** Local network read time. Compare with multiplayer.now to measure local callback delay. */
    readonly received: number
  }
  export interface GameDef<S> {
    rendering?: Rendering
    /** Default lighting for play, serve and pack. "steady" (the default) and "paths" trace rays.
     * "raster" requires Vulkan on Linux or Windows. Override with `light=` when packing or launching. */
    light?: "steady" | "paths" | "raster"
    title: string
    /** The place that the game begins in. */
    first: PlaceName
    /** State that all places and rules share, as `world.state`. */
    state?: S
    /** Called before renderer creation. Can read storage. Launch arguments take priority. */
    display?: () => Display
    /** Runs once per session before the first place starts. Travel and restores keep live controls. */
    start?: (e: Event) => void
    /** Incoming multiplayer events, including while a local menu pauses the world. Read the initial state at "ready". */
    network?: (e: Event & { readonly event: MultiplayerEvent }) => void
    /** Escape or controller Menu when no visible screen handles Back. */
    back?: (e: Event) => void
    /** Artwork for every screen. A function can choose a theme at runtime. */
    theme?: Theme | ((e: Event) => Theme)
    /** Picture pixels per layout pixel before the player's interface size is applied. Defaults to height / 1080. */
    uiScale?: (width: number, height: number) => number
    player?: PlayerDef
    /**
     * More keys for the player, with a name for each. `on.press` and `on.release` of the place get the name, and `player.isDown` asks for it:
     * `keys: { fire: "click", aim: "right_click" }`. Each one gets a button of a gamepad by itself, which `ichor help gamepad` lists. A list has
     * several keys, or says which button it is: `keys: { gas: ["w", "right_trigger"] }`.
     */
    keys?: Readonly<Record<string, Key | Button | readonly (Key | Button)[]>>
    /** Whether rules or poses of the game make effects, such as sparks, dust or fire: `ichor help effects`. Their pieces and lamps are made when a place is loaded. false by default. */
    effects?: boolean
  }
  export type Key = "a" | "b" | "c" | "d" | "e" | "f" | "g" | "h" | "i" | "j" | "k" | "l" | "m" | "n" | "o" | "p" | "q" | "r" | "s" | "t" | "u" | "v" | "w" | "x" | "y" | "z" | "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9" | "0" | "tab" | "space" | "shift" | "ctrl" | "click" | "right_click" | "middle_click" | "up" | "down" | "left" | "right" | "return"
  /** The buttons of a gamepad by their place: `pad_a` is the lower one of the four at the right thumb. `left_stick` and `right_stick` are the sticks pressed down. `pad_menu` sends Back. */
  export type Button = "pad_a" | "pad_b" | "pad_x" | "pad_y" | "pad_up" | "pad_down" | "pad_left" | "pad_right" | "left_bumper" | "right_bumper" | "left_trigger" | "right_trigger" | "left_stick" | "right_stick" | "pad_view"
  /**
   * The player, in game.ts.
   * @example
   * player: { view: "behind", figure: "Delivery_Male_01", camera_back: 3, camera_right: -0.6, camera_up: 0.4, walk: 2 }
   * // Seen at an angle from above, and one walks where one clicks:
   * player: { view: "angle", figure: "Male_Adult_04", click_to_walk: true }
   */
  export interface PlayerDef {
    /** Where the camera is, "eyes" by default. `ichor help View` tells about each. A place can have another one, and `world.camera.show` changes it. */
    view?: View
    /** For "above", "angle" and "side": meters from the camera to the player, 16, 20 and 11 by default. */
    camera_far?: number
    /** The way that it looks, in degrees clockwise from north: 0 by default, and 45 for "angle". */
    camera_turn?: number
    /** How many degrees it looks down: 72, 40 and 6 by default. */
    camera_down?: number
    /** Degrees that the picture takes in from top to bottom: 35, 28 and 35 by default. A small number with a large `camera_far` looks as flat as a drawing. */
    camera_fov?: number
    /**
     * Roofs and walls between such a camera and the player are cut off as in a doll's house, while their shadows and their light stay. This is
     * how many meters above the player's feet, 2.35 by default, or before them in "side". false cuts nothing off.
     */
    camera_cut?: number | false
    /** Whether the mouse is a pointer over the world, in all views but "eyes" and "behind". By default it is in "above" and "angle". Set it to false in "angle" to read relative movement from `world.camera.input`. */
    pointer?: boolean
    /** Whether the player walks to where one clicks, and uses the thing that one clicks on. false by default. */
    click_to_walk?: boolean
    /** Their name in dialogues and captions, "You" by default. */
    label?: string
    /** Meters that the camera of "behind" is back from the player's head. It comes nearer where a wall is behind them. 2.2 by default. */
    camera_back?: number
    /** Meters that it is to the right of the head, so that the player's back does not hide who is ahead. Below 0 it is at the left shoulder. 0.75 by default. */
    camera_right?: number
    /** Meters that it is above the eyes. 0.15 by default. */
    camera_up?: number
    /**
     * Who the player is. All views but "eyes" need it, since they show the player from outside. "none" is for games in which the player has no
     * body, as in a strategy or puzzle game: only the camera moves, with the keys, the wheel, Q and E, and the pointer.
     */
    figure?: FigureName | "none"
    /** The clothes that they begin with, as for a character. `player.wear` changes them. */
    wear?: readonly Wear[]
    /** The other outfits that they come to have on, as for a character. */
    wardrobe?: readonly (Outfit | AnyOf)[]
    /** Meters a second: 1.6, 4 and 0.9 by default. */
    walk?: number
    run?: number
    sneak?: number
    /** How far the player can reach. 2 by default. */
    reach?: number
    /** How hard they throw, in meters a second. 9 by default. */
    throws?: number
    /** Meters: how high the edges are that they pull themselves up to with the jump key, 2.2 at most. 0 by default. `ichor help climbing`. */
    pulls_up?: number
  }

  /**
   * Views of the player. In all but the first two the keys go by the camera, the player turns to where they go, and what is nearest before
   * them is what they use.
   * - eyes: out of the player's eyes
   * - behind: over the shoulder
   * - above: from above, for arcade, strategy and puzzle games
   * - angle: from above at an angle over the corner of the rooms, as isometric games have it
   * - side: from the side, for platformers. The player stays in the lane that they begin in, and W jumps
   * - fixed: the cameras that the place has in `cameras`, one for each area
   */
  export type View = "eyes" | "behind" | "above" | "angle" | "side" | "fixed"

  // ---------------------------------------------------------------------------------------------------------------
  // Kinds of things

  /**
   * A kind of thing, the default export of a file in kinds/. All that can change about it is in `state`.
   * @example
   * export default kind({
   *   model: "oak_door",
   *   state: { locked: true, turn: 0 },
   *   hint: ({ self }) => self.locked ? "Unlock" : self.turn ? "Close" : "Open",
   *   pose: ({ self }) => ({ turn: self.turn, seconds: 0.7 }),
   *   on: {
   *     use({ self, by }) {
   *       if (self.locked && !by.has("office_key")) return by.hint("Locked.")
   *       self.locked = false
   *       // It opens away from whoever stands there.
   *       self.turn = self.turn ? 0 : Math.abs(self.bearing(by)) < 90 ? -95 : 95
   *     },
   *   },
   * })
   */
  export function kind<const S extends Record<string, Data> = {}>(def: KindDef<S, State<NoInfer<S>>>): Kind<State<S>>
  export interface Kind<S> { readonly kind: S }
  /** Beside what is here it can say all that a model says of itself, for a model that says it in another way or not at all: `ichor help ThingFacts`. */
  export interface KindDef<S, T> extends ThingFacts {
    /** A model from assets/ or the library, a box with a color until there is one, or a piece of cloth: `ichor help cloth`. */
    model: ModelName | BoxModel | ClothModel | GarmentModel
    /** What the player reads. The file name by default. */
    label?: string | ((e: Event) => string)
    state?: S
    /**
     * still: solid, and only its pose moves it. loose: it falls and rolls, and can be pushed. thin: it is drawn, but
     * others go through it. flying: an arrow, a bullet or a ball of paint. After a `push`, a `launch` or a spawn with a `speed` it
     * flies with its front ahead, meets everything at any speed, stays where it hit, also on someone who walks on, and its `hit`
     * rule tells what that is. As its model says by default, which is "still" for most.
     */
    body?: "still" | "loose" | "thin" | "flying"
    /** For a kind that rules bring with `spawn` or `launch`: how many of them can be there at a time. They are made ready when a place is loaded, and without this there are none. The oldest one that flies or has `seconds` makes room for a new one. */
    most?: number
    /** Names that rules give to those that they spawn, so that `world.thing("boss")` knows them: `names: ["boss"]`. */
    names?: readonly string[]
    /** Other models that its `pose` can give it, such as a broken one: `forms: ["vase_broken"]`. They are made ready when a place is loaded. */
    forms?: readonly ModelName[]
    /** The models that `self.show` shows copies of. */
    shows?: readonly ModelName[]
    /**
     * For what is made to be aimed, as a gun, a bow or a camera: how it is held, and where. Whoever has it in their hand points its front at what they
     * aim at: the player at the middle of the picture, and a character at who `aimAt` names. It needs `carry`. `ichor help aiming` has an example.
     */
    aim?: Aim
    /** Whether the player gets help to aim at it: the view of a gamepad turns slower while it is in the middle, as it does for characters. */
    target?: boolean
    /** Whether `use` puts it into the player's hands. Its `hold`, or that of its model, says how they have it: `ichor help hands`. */
    carry?: boolean
    /**
     * Where it is worn: `worn: "head"`. `use` and `give` put it on, and it shows there and shines for as long as it is among someone's `items`,
     * whatever their hands do. Of several things for one place the last one shows. `shift` moves it by meters to its right, up and to its
     * front. With `long: true` a rifle or a sword is across the back with its front up, or hangs from the belt with its front down.
     * `ichor help worn` has an example.
     */
    worn?: WornPlace | { readonly on: WornPlace; readonly shift?: Vec3; readonly long?: boolean }
    /** What the player reads beside the use key, E, while they look at it and can use it. While it returns null it can't be used, and what is in or behind it can. */
    hint?: (e: ThingEvent<T>) => string | null
    /** How the thing stands beside how it was placed, as a function of its state. The engine moves it there. */
    pose?: (e: ThingEvent<T>) => Pose
    /** How it goes along the `way` that a place gives it, as a function of its state. */
    travel?: (e: ThingEvent<T>) => Travel
    /**
     * Whether people can get into it and drive it, as a car, a van or a moped. `drives: true` is for a model that says where its wheels and its seats are, as
     * those of the library do. What the kind says goes before that, such as `drives: { speed: 20 }`. `use` gets in and out, and the walk keys drive. It is loose
     * then, and needs a `weight`. `ichor help vehicles` has examples.
     */
    drives?: boolean | Partial<Drives>
    /**
     * Whether people climb it, and how: a "ladder" or a net from its front and its back, and a "rope" or a vine from all around. With true it is as its
     * model says. `ichor help climbing`.
     */
    climb?: boolean | "ladder" | "rope"
    /** Rules: what happens when. */
    on?: ThingRules<T>
    /** Rules of your own, for `after` and `send`. */
    events?: Readonly<Record<string, (e: ThingEvent<T>) => void>>
  }
  /** How something drives. Its wheels and its seats have to be there. Points are in meters of its model, whose front is at -z. */
  export interface Drives {
    /** The most meters a second that it gets to: 40 by default, which is 144 km/h. */
    readonly speed?: number
    /** Meters a second that it gains in a second at first. 4.5 by default. */
    readonly speeds_up?: number
    /** Degrees that the wheels turn that steer. 34 by default. */
    readonly steers?: number
    /** How well its tires hold: 1 by default, 0.5 for old ones and 1.6 for a race car. On gravel, grass and snow all of them hold less. */
    readonly grip?: number
    /** The tops of its seats, that of the driver first. */
    readonly seats: readonly Vec3[]
    /**
     * Its wheels: the middle of each, its radius, how wide it is, which is 0.21 by default, and whether the driver steers it. The hand brake holds those that they don't
     * steer. In a model out of parts, `wheel: 0` on a part says that it turns with the first of them, and so on. In a model file, `wheel` in the `extras` of a node does.
     */
    readonly wheels: readonly { readonly at: Vec3; readonly radius: number; readonly wide?: number; readonly steers?: boolean }[]
    /** Where its lamps are: white ones that shine ahead, and red ones at its back. A driver has them on in the dark. Without them it has none. */
    readonly lamps?: { readonly front?: readonly Vec3[]; readonly rear?: readonly Vec3[] }
    /** Meters from its floor up to the tops of its seats, for the feet of passengers: 0.42 by default. */
    readonly floor?: number
    /** Whether one sits astride and holds a handlebar, as on a moped. By default the driver sits behind a steering wheel, and passengers as on a chair. */
    readonly astride?: boolean
    /** Whether it stays upright by itself and leans into curves, as what has one wheel behind the other. */
    readonly leans?: boolean
    /** Whether one gets in and out through a door, and hears it. */
    readonly doors?: boolean
    /** How high its motor sounds beside that of a car: 1 by default, 1.7 for a moped, and 0.7 for a tractor. */
    readonly motor?: number
    /** False when its model has the wheels in one piece with the rest, as a scan can. They don't turn in the picture then. */
    readonly wheels_turn?: boolean
  }
  /** A hat goes around the "head", a headlamp to the "forehead", a mask before the "face", and glasses before the "eyes". What is in the "left_hand" stays there, and needs a `hold`. */
  export type WornPlace = "head" | "forehead" | "face" | "eyes" | "back" | "belt" | "left_hand"
  /** How something is made to be aimed. The points are in meters of its model, whose front is at -z. */
  export interface Aim {
    /** A rifle has the left hand below it all the time, and a pistol is in both hands before the eyes. */
    readonly as: "rifle" | "pistol"
    /** Where shots leave it. */
    readonly muzzle: Vec3
    /** Where the right hand has it, and where the left one does. */
    readonly grip: Vec3
    readonly rest: Vec3
  }
  /**
   * What a model says of itself, and what a kind can say in its place. Each is needed only for what a game does with the thing, and `ichor try` asks for it then.
   * @example
   * // kinds/jug.ts, for a file of your own without a script
   * export default kind({ model: "jug", body: "loose", carry: true, hold: { grip: "around", thumb: "top", at: [0.07, 0.12, 0] }, rim: 0.06 })
   */
  export interface ThingFacts {
    /** Kilograms, for what is loose, flies or drives. What flies goes straight on with 0. */
    weight?: number
    /** What most of it is made of, for how it sounds and what comes off it where it is hit. What is solid needs it, unless all of its materials are the same, as with one that is all oak. A box is plastic by default. */
    made_of?: Stuff
    /** How a hand has it, for what is carried or worn. A model of the `forms` that a kind can have says its own, unless the kind says one for all. */
    hold?: Hold
    /** How wide the opening at its top is that one drinks from, in meters: 0.08 for a cup, 0.03 for a bottle. `act("drink")` needs it. */
    rim?: number
    /** The middle of the top of its seat, for what someone sits down on: [0, 0.45, 0] for a chair. Its front is where they look. */
    seat?: Vec3
    /** Where a hand has it to open or use it, such as the knob of a door. A door with a `use` rule needs it. Someone behind it has the same place on that side. Without it a hand goes to the place of the thing that is nearest to it. */
    handle?: Vec3
    /**
     * Where it goes when a place only says in which area it is, as in `{ in: "hall" }`. What is still needs it for that. "floor": along the walls, or else anywhere.
     * "wall": it hangs on one, at the `height` of the put. "ceiling": it hangs in the middle. "rug": it lies anywhere, and other things stand on it, as on a rug or on the floor of a tent.
     */
    stands?: "floor" | "wall" | "ceiling" | "rug"
    /**
     * For a large model that is hollow: "room" when people and things can be inside of it, as in a house or a tent, and "way" when someone can walk through, as through an
     * arch. Nobody walks into others, whatever is between their parts.
     */
    inside?: "room" | "way"
    /** Whether it stands in a row with others that say so, as walls and fences do. They can share some centimeters where they meet. */
    joins?: boolean
  }
  export type Stuff = "stone" | "plaster" | "brick" | "wood" | "glass" | "metal" | "fabric" | "grass" | "plastic" | "ceramic" | "rubber"
  /**
   * How a hand has something. Left and right are as seen from the front of its model, which is at -z.
   * @example
   * hold: { grip: "around", thumb: "top" }                       // a bottle
   * hold: { grip: "handle", at: [0, 0.35, 0], thumb: "left" }    // a suitcase, whose left side goes ahead
   * hold: { grip: "two_hands", at: [0, 0.2, 0] }                 // a crate
   * hold: { grip: "flat", thumb: "back", palm: "bottom" }        // a book that lies on its back cover
   */
  export interface Hold {
    /**
     * around: the fingers go around it, as a bottle. flat: between the thumb and the fingers, as a book or a key. level: on the hand with its top up,
     * as a plate. handle: it hangs from the hand, as a suitcase or a bucket. two_hands: before the belly, as a crate. ahead: its front looks to
     * where they look, as that of a flashlight. blade: its front is up, as that of a sword, and its right side is ahead, where a knife has its edge.
     */
    readonly grip: "around" | "flat" | "level" | "handle" | "two_hands" | "ahead" | "blade"
    /** The point of the model that the hand has, or for two hands the one between them. "handle", "two_hands", "ahead" and "blade" need it. Without it, it is the middle, or for "flat" the edge. Two hands are at the sides there. They are nearer to the body where the arms are too short, and below it where it is too wide. */
    readonly at?: Vec3
    /** The side of it that is at the thumb. "around", "flat", "handle" and "ahead" need it. The thumb looks up, and for "handle" ahead. For "ahead" it is "front" when the fingers go around what looks ahead, as around a flashlight, and "top" when they go around a grip below it that slopes back a little, as that of a drill. */
    readonly thumb?: Side
    /** The side of it that lies on the palm, so that the one across from it is to be seen. "flat" needs it. */
    readonly palm?: Side
    /** How thick it is there in meters, for the fingers. As thick as the whole model by default, and 0.022 for "handle". */
    readonly thick?: number
    /** Whether the player holds up what hangs by its handle, such as a lantern, so that a view out of their eyes shows it. Without this, and for everybody else, it hangs beside the leg. */
    readonly raised?: boolean
  }
  /** A side of a model. Left and right are as seen from its front, which is at -z: left is +x. */
  export type Side = "top" | "bottom" | "front" | "back" | "left" | "right"
  export interface BoxModel { readonly box: Vec3; readonly color?: Color }
  /**
   * A piece of real cloth. It falls, folds and slides as heavy and as stiff as its fabric is, lies on whatever is solid, gets caught on
   * corners and hooks, and lets light through. It needs a picture to move: without one, as in `ichor try`, it stays as it was put.
   * `put` lays it down flat, and with `on` it falls over that. A saved game keeps where it was put and what holds it, and not its folds.
   * @example
   * // kinds/shawl.ts
   * export default kind({
   *   model: { cloth: [1.4, 1.4], fabric: "silk", fabrics: ["wool"], color: "#8a2f3c" },
   *   state: { fabric: "silk" as Fabric },
   *   pose: ({ self }) => ({ fabric: self.fabric }),
   * })
   * // kinds/curtain.ts
   * export default kind({ model: { cloth: [1.8, 2.3], fabric: "linen", hangs: "top" }, on: { use({ self }) { self.release("top") } } })
   * // In a place: things: { shawl: put("shawl", { on: "lamp" }), curtain: put("curtain", { in: "hall", against: "north", height: 0.2 }) }
   */
  export interface ClothModel {
    /** Meters across it and up along its warp, from 0.05 to 12. It lies with its upper edge to its front. */
    readonly cloth: readonly [wide: number, long: number]
    readonly fabric: Fabric
    /** Other fabrics that the `pose` of its kind can give it: `fabrics: ["wool", "denim"]`. They are made ready when a place is loaded. */
    readonly fabrics?: readonly Fabric[]
    readonly color?: Color
    /** It begins upright, held by these parts: a curtain by its "top", a flag by its "left" edge, a towel by [0.5, 1]. Each one is a grip that `release` lets go by the name of the part, and by "point_1", "point_2" and so on for points. */
    readonly hangs?: ClothPart | readonly ClothPart[]
    /** Pairs of parts that its pose closes with `fastened`: a zip between two edges, or a button from one point to another. */
    readonly fastens?: Readonly<Record<string, readonly [ClothPart, ClothPart]>>
    /** Meters of its edge that are folded under and sewn, 0 to 0.1. 0.01 by default, and 0 leaves it as it was cut. Less light goes through the two layers. */
    readonly hem?: number
    /** Meters between those of its points that move, 0.01 to 0.03. 0.01 by default, which small folds need. With 0.02 a quarter of the points is left, which the graphics card moves much faster, and folds are larger. It is drawn as round either way. */
    readonly points_apart?: number
    /** Seconds for which it has already been falling when the place shows first, 0 to 10, so that it lies there from the start. What holds it then does so from the start too. People are not in its way yet. */
    readonly settled?: number
  }
  /**
   * A garment as a thing of the place: the same cloth that people wear, cut for the body of one figure. It falls and folds, lies on a chair or a floor and is
   * gripped like any other cloth. Whoever has this figure can put it on with `wear`, and it is on nobody again when they take it off. Then it still lies around
   * them as it did, until it is put somewhere or grips pull it off.
   * @example
   * // kinds/coat.ts
   * export default kind({
   *   model: { garment: "jacket", figure: "ann", dye: "#3a2f28" },
   *   on: { use({ self, by }) { by.wear([...by.wears, self]) } },
   * })
   * // In a place: things: { coat: put("coat", { on: "chair" }) }
   * // In a rule of who wears it: self.wear(self.wears.filter(w => w.thing !== "coat")); world.thing("coat").put({ on: "chair" })
   */
  export interface GarmentModel {
    readonly garment: GarmentName
    /** Whose measures it is cut to. Only people with this figure can wear it. */
    readonly figure: FigureName
    /** Its color, that of its file by default. A pose changes it with `color`. */
    readonly dye?: Color
    /** Place it in its wearing orientation, for example a cap resting on a shelf. It can still fall
     * or fold. By default loose garments lie on their backs. Hanging garments always start upright. */
    readonly upright?: boolean
    /** It begins upright, held at a place or several, until a rule lets go: `hangs: "collar"` until `release("collar")`. */
    readonly hangs?: GripName | readonly GripName[]
    /** Seconds for which it has already been falling when the place shows first, 0 to 10, so that it lies there from the start. */
    readonly settled?: number
  }
  /** A point of a cloth, from [0, 0] at its lower left corner to [1, 1] at the upper right one as one faces it, or a corner or a whole edge by its name. */
  export type ClothPart = readonly [across: number, up: number] | "top" | "bottom" | "left" | "right" | "top_left" | "top_right" | "bottom_left" | "bottom_right"
  /**
   * What takes hold of a cloth, how, and where. A grip never moves the cloth when it takes hold: a hand or whatever else holds waits until it is within 3 cm of
   * the cloth at that place, and then holds it as it lies there. So a clip brings the hand to the cloth, and `grips` of the cloth tells how far it still is.
   *
   * Any number of grips can be at one cloth, and each lets go with `release` and its name. With the same name again it goes on, and with someone else as `by`
   * they take over once they are near enough.
   * @example
   * self.grip("left", { at: "top_left", by: player, bone: "left_hand" })
   * self.grip("rail", { at: "top" })
   * // A jacket, at a place that its file names. The valet lets go as soon as the hand has it.
   * coat.grip("right", { at: "front_left", by: self, bone: "right_hand" })
   * if (coat.grips["right"]?.holds) coat.release("valet")
   * // What lies at a point of the world, wherever that is on the cloth.
   * coat.grip("tug", { at: [0.4, 1.1, -1.9], by: self })
   */
  export interface Grip {
    /** The part of the cloth, for a garment a place that its file names, or a point of the world for the cloth that lies within 3 cm of it. */
    readonly at?: ClothPart | GripName | Vec3
    /** Who or what holds it: someone, a thing, a point of the world, or a spot. Without it the part stays in the air where it is. */
    readonly by?: Person | Thing | ThingName | Spot | Vec3
    /** What of someone holds it. "right_hand" by default. */
    readonly bone?: "right_hand" | "left_hand" | "head" | "chest" | "hips" | "right_foot" | "left_foot"
    /** Meters beside the middle of what holds it: to its right, up and to its front. */
    readonly shift?: Vec3
    /** Let a hand adjust toward the indicated patch within this many meters. The arm keeps its length and the hand keeps the adjustment until release. */
    readonly reach?: number
    /** Newtons. When something pulls harder, the cloth slips out. A hand has 40 by default, and all else holds whatever comes. */
    readonly strength?: number
  }
  /** Grips by their names. One that is not near enough to its place yet doesn't hold, and `off` tells how many meters are missing, or null until the next
   * picture has measured it. In a test there is no picture, so every grip holds. */
  export type Grips = Readonly<Record<string, { readonly holds: boolean; readonly off: number | null }>>
  /** What a line takes hold of: see `grip` of the world. */
  export interface LineGrip {
    /** "pointer" is the mouse over the world, or the middle of the picture in a view without one. */
    readonly by?: "pointer" | { readonly from: Vec3 | Thing | Person | Spot; readonly to: Vec3 | Thing | Person | Spot }
    /** Meters to bring it nearer along the line, or farther below 0. They add up. While the pointer holds something, the wheel does that too. */
    readonly nearer?: number
    readonly strength?: number
  }
  /** Values shared by all parts of this object. Shaders read game_tag(F, id) and game_data(F, id). */
  export interface RenderData {
    /** Game-defined integer from 0 to 16777215, independent of scene indices. */
    renderTag?: number
    /** Four finite floats per object. Defaults to zero. */
    shaderData?: readonly [number, number, number, number]
    /** Bit mask for capture cameras. Defaults to 1. */
    layers?: number
  }
  export interface Pose extends RenderData {
    /** Attach to another thing by name. The parent's origin and axes replace the placement. */
    parent?: ThingName | null
    /** Translation in parent or placement axes, with -z forward. */
    local?: Vec3
    /** Degrees about x, y (clockwise from above), z. Composed in YXZ order. Overrides tilt, turn, roll. */
    rotation?: Vec3
    /** Degrees around the local z axis. */
    roll?: number
    /** Local center of rotation in meters. Overrides the model hinge. */
    pivot?: Vec3
    /** Visual scale on the three local axes. Physics retains the model's declared size. */
    scale?: number | Vec3
    /** Degrees around its hinge, clockwise from above. The hinge is that of the model, or its middle. */
    turn?: number
    /** Degrees that its front goes up. */
    tilt?: number
    /** Meters to its right, up and to its front. */
    slide?: Vec3
    /** How long the way there takes. 0 by default. */
    seconds?: number
    /** Whether it is there at all. true by default. What does not show at the start takes no room, so others can be put where it is. */
    shown?: boolean
    /** Another model for it, from assets/ or the library, such as a broken one, which `forms` of its kind has to name: `forms: ["vase_broken"]`. */
    model?: ModelName
    /** Whether what glows on its model gives light. true by default. `ichor help light` has a lamp with a switch. */
    lit?: boolean
    /** How fast the `clips` of its model run: 1 as they were made, 0 to stand still, and less than 0 backwards. The parts that they move
     * do that over and over, such as the sails of a windmill: `play: self.wind`. What is solid stays as it is without them. */
    play?: number
    /** An effect that goes on for as long as the pose has it, on top of the thing and as wide as that: `effect: self.burns ? "fire" : null`. `ichor help effects` lists them all. */
    effect?: EffectName | PoseEffect | null
    /** For a cloth: another fabric, which `fabrics` of its model has to name, and another color. It goes on as it lies, as heavy and as stiff as the new one. */
    fabric?: Fabric
    color?: Color
    /**
     * For a cloth: which of its `fastens` are closed, and for a garment those that its file names, which are as that says without this. Nothing is pulled
     * together: a button closes once it is within 3 cm of its hole, and a zip tooth after tooth, from the lower or left end on, as far as a number from 0 to 1
     * says. What opens does so at once. `closed` of the cloth tells how much of each is.
     * @example
     * pose: ({ self }) => ({ fastened: { chest: self.buttoned, front: self.zipped } })
     */
    fastened?: Fastened
  }

  /**
   * How a train, a ferry, a cable car or a platform goes along the points that its place gives it: `ichor help platforms`. Whoever and
   * whatever stands on it goes along.
   * @example
   * // kinds/ferry.ts
   * export default kind({
   *   model: "ferry",
   *   state: { runs: true },
   *   travel: ({ self }) => ({ speed: self.runs ? 3 : 0, wait: 5 }),
   *   on: { arrive({ self, point }) { self.sound("horn") } },
   * })
   * // In a place, from where it is put over these points and back:
   * ferry: put("ferry", { at: [0, 0, 0], way: [[0, 0, -20], [12, 0, -30]] })
   */
  export interface Travel {
    /** Meters a second. With 0 it stops where it is, and goes on from there later. */
    readonly speed: number
    /** After the last point: "back" the same way, which is the default, "round" to where it began, or "stop". */
    readonly then?: "back" | "round" | "stop"
    /** Seconds that it stands at each point. Without it, it only stands where it turns back. */
    readonly wait?: number
    /** Whether its front looks to where it goes, up and down slopes too. false by default. */
    readonly turns?: boolean
    /** Meters a second for each second that it speeds up. 1.2 by default. */
    readonly speeds_up?: number
  }

  /** What `ichor help effects` lists. */
  export type EffectName = "sparks" | "embers" | "splinters" | "chips" | "shards" | "drops" | "dust" | "smoke" | "steam" | "fire"
  /** How an effect differs from what is usual. Its name decides all the rest. */
  export interface EffectLook {
    /** About how many meters it is across. */
    readonly size?: number
    /** For dust, smoke and steam. */
    readonly color?: Color
    /** The direction that most of it flies in, up by default. */
    readonly toward?: Vec3
  }
  /** `at` is where it begins beside the thing's place, in meters to its right, up and behind it, on top of it by default. */
  export interface PoseEffect extends EffectLook { readonly name: EffectName; readonly at?: Vec3 }

  /** What each rule gets. */
  export interface Event { readonly world: World; readonly player: Player }
  export interface ThingEvent<S> extends Event { readonly self: Thing<S> }
  export interface ThingRules<S> {
    /** Once, when the place begins. */
    start?(e: ThingEvent<S>): void
    /** Sixty times a second. Prefer the other rules: this one costs time in every tick. */
    tick?(e: ThingEvent<S>): void
    /** The player presses the use key at it, or a character uses it. */
    use?(e: ThingEvent<S> & { readonly by: Person }): void
    /** Someone begins to touch it: they run into it, or step on it or into it when its `body` is "thin", as with a board that creaks. */
    touch?(e: ThingEvent<S> & { readonly by: Person }): void
    /** It strikes something, or something strikes it. */
    hit?(e: ThingEvent<S> & Strike): void
    /** Someone took it, after it is in their hands. */
    taken?(e: ThingEvent<S> & { readonly by: Person }): void
    /** The player clicks on it with the pointer, from however far away. */
    click?(e: ThingEvent<S> & { readonly by: Person }): void
    /** It came to a point of its way: 0 is where the place put it, 1 the first point of `way`. */
    arrive?(e: ThingEvent<S> & { readonly point: number }): void
    /** It moves and presses someone against something. Without this rule it stops until they are out of its way. */
    crush?(e: ThingEvent<S> & { readonly by: Person }): void
    /** Someone got into it, for what drives. `self.driver === by` tells whether they drive. */
    get_in?(e: ThingEvent<S> & { readonly by: Person }): void
    get_out?(e: ThingEvent<S> & { readonly by: Person }): void
  }

  /** `speed` is in meters a second. `other` is what it met, or null for the level, `normal` the way out of the surface there, and `part` where someone was hit. */
  export interface Strike { readonly speed: number; readonly at: Vec3; readonly normal: Vec3; readonly other: Met | null; readonly part: "head" | "body" | null }
  /**
   * Any thing, a character or the player. Its kind tells which state it has.
   * @example
   * const hit = player.shoot()
   * if (hit?.what?.kind === "bottle") hit.what.broken = true
   */
  export type Met = { [K in KindName]: ThingOf<K> }[KindName] | (Player & { readonly kind: never })
  /** What a line met. */
  export interface Hit {
    readonly at: Vec3
    /** The way out of the surface there. */
    readonly normal: Vec3
    readonly meters: number
    /** The thing or the person, or null for the level itself. */
    readonly what: Met | null
    /** Which part of a person it is. */
    readonly part: "head" | "body" | null
    /** What it is made of. People are fabric. It is null for a thin thing whose kind and model do not say it. */
    readonly like: Stuff | null
  }

  /** Where something is, and what can be done with it. */
  export interface Body {
    readonly name: ThingName
    readonly kind: KindName
    /** Whether it is the player. */
    readonly is_player: boolean
    /** The `label` of its kind, for what the player reads. */
    readonly label: string
    readonly at: Vec3
    readonly heading: number
    /** The area that it is in. */
    readonly area: AreaName | null
    readonly shown: boolean
    /** Whether `remove` took it out of the world, or its seconds are over. */
    readonly removed: boolean
    /** Meters to something. */
    distance(to: Body | ThingName | Spot | Vec3): number
    /** Degrees from its front to something, clockwise from above, from -180 to 180: 0 is right in front of it, 90 to its right and 180 behind it. */
    bearing(of: Body | ThingName | Spot | Vec3): number
    /** Calls one of `events` after some seconds. */
    after(seconds: number, event: string): void
    /** Calls one of `events` now. */
    send(event: string): void
    /** Makes a sound here: one of the engine's, or a file in assets/ by its name. `ichor help sounds` lists them all. */
    sound(name: SoundName, how?: Loudness): void
    /** Lets sparks, dust or the like come out of its middle, once: `self.effect("sparks")`. `ichor help effects` lists them all, and one that goes on is in its pose. */
    effect(name: EffectName, how?: EffectLook): void
    /** Puts it somewhere else at once: at a spot, in front of a thing, at a point, or by a relation as in a place. What a rule takes a little
     * further in each tick `moves` there: `self.put([x, y, z], { moves: true })`. Then it pushes what is in its way, and others see and hear it move. */
    put(where: Where | Spot | ThingName | Vec3, how?: { readonly moves?: boolean }): void
  }
  /** `loud` is 1 for how loud a sound usually is, and 0.1 is 20 dB quieter. Characters hear it too, but with `only_player` it is for the player alone, as a heartbeat is. */
  export interface Loudness {
    readonly loud?: number
    readonly only_player?: boolean
    /**
     * With true the sound goes on as a loop: it moves with the thing or stays at its point, until the same call with `on: false`, and ends when
     * the thing is removed. The same call again only changes how loud it is, so `self.sound("radio", { on: self.playing })` can be in a tick.
     * Characters get `hear` once, when it begins to reach them.
     */
    readonly on?: boolean
    /** Whether the loudness of speech in the settings counts for it, as for a file with a spoken line. The one of effects does by default. */
    readonly speech?: boolean
  }
  /** A thing with its state: `self.open`, `world.thing("safe").open`. */
  export type Thing<S = {}> = S & Body & {
    readonly is_player: false
    /** Current world orientation as a unit quaternion [x,y,z,w]. */
    readonly orientation: readonly [number, number, number, number]
    /** Convert local points to world coordinates and back. */
    toWorld(point: Vec3): Vec3
    toLocal(point: Vec3): Vec3
    /** Who holds it. */
    readonly holder: Person | null
    /** Meters a second. For what drives it is along its front, and below 0 backwards. */
    readonly speed: number
    /** Who drives it, and all who are in it, for a kind that `drives`. */
    readonly driver: Person | null
    readonly riders: readonly Person[]
    /** Takes it out of the world. One that was spawned does not come back. */
    remove(): void
    /** Changes its speed at once, for loose things and for what flies. */
    push(speed: Vec3): void
    /** Lets it stay where it is, whatever it was doing, and go along with something or someone: `self.stick(other)` in a `hit` rule. A `push` frees what flies. */
    stick(to?: Body | null): void
    /**
     * Shows copies of a model, until the next time with the same model. An empty list shows none. They throw shadows and are seen
     * in mirrors, but everyone goes through them, and what glows in them lights nothing else. The kind names the model: `shows: ["moth"]`.
     */
    show(copies: Copies, how: { readonly model: ModelName }): void
    /** For a cloth: lets someone or something take hold of it, or goes on with the grip that has this name. `ichor help Grip` has examples. */
    grip(name: string, how: Grip): void
    /** World position of a mesh grip mark or the center of a fabric region, even after release. Uses the last measured
     * frame and returns null until cloth has been measured, including in ichor try.
     * @example
     * const cuff = coat.cloth_at("cuff")
     * if (cuff && cuff[1] > self.at[1] + 0.5) self.act("pull_sleeve")
     */
    cloth_at(at: ClothPart | GripName): Vec3 | null
    /** For a cloth: lets a grip go, or all of them. */
    release(name?: string): void
    /** For a cloth: its grips by their names. One that the cloth was pulled out of is gone from them. */
    readonly grips: Grips
    /**
     * For a garment that is a thing: what of it is not where it belongs on someone, with the centimeters that are left. It is on when nothing is: what holds it
     * lies at its place, and hands and feet are through its sleeves and legs to within 8 cm. `null` while there is no picture that moves cloth, as in ichor try.
     * @example
     * if (coat.pieces_off(self)?.length === 0) self.wear([...self.wears, { garment: "jacket", thing: "coat", as_it_is: true }])
     */
    pieces_off(who: Character | Player): readonly { readonly piece: string; readonly cm: number }[] | null
    /** For a cloth: how much of each of its fastenings is closed now, from 0 to 1. */
    readonly closed: Readonly<Record<string, number>>
    /** Whether it lies still, for a cloth and for loose things. Where a cloth is, `at` tells: its middle as it lies now. */
    readonly rests: boolean
  }
  /**
   * Hundreds of places for one model, out of a function that is written for that: `ichor help kernels`. Some loaves on a shelf are
   * simpler as parts of one model, with `each`, or as things of their own.
   */
  export interface Copies { readonly count: number }
  export interface Copy extends RenderData {
    readonly at: Vec3
    /** Same x,y,z angles as Pose.rotation, in degrees. */
    readonly rotation?: Vec3
    readonly scale?: number | Vec3
  }
  /** Make a batch for self.show from TypeScript. Reuse the previous buffer for the same batch size.
   * @example
   * self.show(copies([{ at: [0, 0, -4], rotation: [0, 45, 0], scale: [2, 1, 1] }]), { model: "chair" })
   */
  export function copies(list: readonly Copy[], reuse?: Copies): Copies

  // ---------------------------------------------------------------------------------------------------------------
  // Characters

  /**
   * A kind of character, the default export of a file in kinds/. It does one task at a time: goTo, follow, pickUp, act and so on
   * begin one, and the last one counts. `done` tells when it is over, so that a rule can begin the next.
   * @example
   * export default character({
   *   figure: "guard",
   *   state: { calm: true },
   *   sight: { far: 14, wide: 110 },
   *   on: {
   *     hear({ self, sound }) { self.goTo(sound.at) },
   *     see({ self, who }) { if (who.is_player) self.follow(who, { run: true, distance: 0.5 }) },
   *     lose({ self }) { self.lookAround(4); self.after(4, "calm_down") },
   *   },
   *   events: { calm_down({ self }) { self.calm = true; self.patrol() } },
   * })
   */
  export function character<const S extends Record<string, Data> = {}>(def: CharacterDef<S, State<NoInfer<S>>>): CharacterKind<State<S>>
  export interface CharacterKind<S> { readonly character: S }
  export interface CharacterDef<S, T> {
    /** Of the library, or made for this game out of a model from anywhere: ichor add character thief.glb game=games/heist name=thief. ichor help bodies
     * Its model says of which fabric its clothes are. ichor do material thief_cloth_0 fabric=wool gives them another one, which materials.json keeps.
     * With the figure of an animal, such as "dog", the character walks as that animal does, carries things in its mouth and does an AnimalAct. ichor help animals */
    figure: FigureName
    /** Their clothes when they come into the world, as real cloth: wear: ["jeans", { garment: "tee", dye: "#aa3333" }]. What lies over what is up to the
     * garments, not to the order here. Only for a figure without clothes of its own. `self.wear` changes them. ichor help clothes */
    wear?: readonly Wear[]
    /**
     * The other outfits that they come to have on. The engine has these ready, and `wear` in a rule takes one of them, in any colors, or nothing at all.
     *
     *   wardrobe: [["jeans", "tee", "jacket"], ["jeans", "tee", { kind: "coat" }]]
     *   wardrobe: [{ any: ["jeans", "tee", "jacket"] }]
     */
    wardrobe?: readonly (Outfit | AnyOf)[]
    label?: string | ((e: Event) => string)
    state?: S
    /** For those whom rules spawn: how many of them can be there at a time. They are made ready when a place is loaded, and without this there are none. Each has a body of its own, which takes memory. */
    most?: number
    /** Names that rules give to those whom they spawn, so that `world.thing("boss")` knows them: `names: ["boss"]`. */
    names?: readonly string[]
    /** Meters a second: 1.3, 3.6 and 0.9 by default, and for an animal what its figure says. */
    walk?: number
    run?: number
    sneak?: number
    /** How far they make someone out in good light, and the degrees from left to right that they take in. Darkness, distance
     * and the edge of the eye make it slower. false for someone who takes no notice. */
    sight?: { readonly far?: number; readonly wide?: number } | false
    /** How far they hear: 1 by default, 2 for twice as far, 0 for nothing. With 1 and nothing in between, they hear steps of someone who walks from 5 m away, who runs from 15 m, and who sneaks only when they touch. Rain and machines cover that. `ichor help sounds` has the others. */
    hearing?: number
    /** What they notice beside the player: kinds of things or characters. */
    notices?: readonly KindName[]
    hint?: (e: CharacterEvent<T>) => string | null
    on?: CharacterRules<T>
    events?: Readonly<Record<string, (e: CharacterEvent<T>) => void>>
  }
  export interface CharacterEvent<S> extends Event { readonly self: Character<S> }
  export interface CharacterRules<S> {
    start?(e: CharacterEvent<S>): void
    tick?(e: CharacterEvent<S>): void
    use?(e: CharacterEvent<S> & { readonly by: Person }): void
    touch?(e: CharacterEvent<S> & { readonly by: Person }): void
    /** They made someone or something out that they had not in sight before. */
    see?(e: CharacterEvent<S> & { readonly who: Person | Thing }): void
    /** What they saw is out of sight. `last` is where they saw it last. */
    lose?(e: CharacterEvent<S> & { readonly who: Person | Thing; readonly last: Vec3 }): void
    /** They heard something that they do not see. */
    hear?(e: CharacterEvent<S> & { readonly sound: Heard }): void
    /** Their task is done. */
    done?(e: CharacterEvent<S> & { readonly task: Task }): void
    /** The player clicks on them with the pointer. */
    click?(e: CharacterEvent<S> & { readonly by: Person }): void
    /** They can't get where the task sends them. A shut door is in their way like a wall: `self.use("office_door")` opens it, and they can go through once it is open.
     * goTo and other tasks end with that. Those who follow or patrol go on as soon as there is a way again. */
    stuck?(e: CharacterEvent<S> & { readonly task: Task }): void
    /** Something loose or something that flies hits them. */
    hit?(e: CharacterEvent<S> & Strike): void
  }
  export interface Heard { readonly name: SoundName; readonly at: Vec3; readonly area: AreaName | null; /** From 0 to 1. */ readonly level: number; readonly by: Person | Thing | null }
  export type Task = "goTo" | "follow" | "flee" | "patrol" | "lookAt" | "lookAround" | "sit" | "stand" | "fall" | "use" | "pickUp" | "putDown" | "handOver" | "throw" | "knock" | "act" | "wait" | "getIn" | "getOut" | "drive" | "none"
  /** Gestures for `act`. They only show, and change nothing in the world. */
  export type Gesture =
    | "wave" | "point" | "nod" | "shake_head" | "shrug" | "clap" | "cheer" | "laugh" | "think" | "yawn" | "cough" | "stretch"
    | "hands_up" | "startle" | "drink" | "dance" | "phone"
    /** To fight. The blow lands about 0.4 s after a punch or a kick begins, 0.55 s after a swing with both hands, as of a bat, and 0.5 s
     * after a slash with one hand, as of a sword. `hit` is what someone does who was struck. */
    | "punch" | "kick" | "swing" | "slash" | "hit"
    /** Those of this game, made by `ichor add clip`. */
    | ClipName
  /** How someone carries their whole body. `ichor help stance` tells about each. */
  export type Stance = "block" | "crouch" | "crawl" | "climb" | "swim" | "push" | "drive" | "ride" | ClipName
  /** What a character with the figure of an animal does with `act`, and what its figure has clips for. Others hear `bark` and
   * `howl`. `at` is what it eats, sniffs at or attacks, as in `self.act("sniff", { at: "bag" })`: it turns there, and is to be near. */
  export type AnimalAct = "eat" | "drink" | "sniff" | "bark" | "howl" | "attack" | "shake" | "wag" | "sit" | "lie" | "sleep" | "die" | keyof AnimalClips
  /** What `act` takes: gestures for a person, the others for an animal. */
  export type Act = Gesture | AnimalAct

  /** A cloth action in seconds from the start of a gesture. Give the cues in time order.
   * Use a garment that is a thing of the place for `take_off`. It stays where it was on the body.
   * `put_on` wears that same cloth in place and lets go of it. If it is still too far away, the grips
   * stay on and the outfit stays as it was. Give `put_on` an `until` time to let it fit as the cloth
   * settles. Other cues still run on time. Check `pieces_off` or `wears` after the cue.
   * A grip takes hold when the hand reaches the fabric. Omit `at` to catch the part touching the hand.
   * With `reach` and no `at`, the hand aims for the nearest fabric within reach. On a garment,
   * the fingers hold the triangle they touched. Other folds stay free.
   * To adjust a worn garment, grip it and release it. A later `take_off` keeps any active grips.
   * A hand stops trying when the gesture ends or is replaced. Set `until` in seconds from the start
   * of the gesture for a shorter reach. Once caught, the grip lasts until released or pulled loose.
   * With `if_held: ["left", "right"]`, skip this cue unless the person already holds this cloth
   * by both named grips. Set `until` to wait for contact up to that time. An expired cue
   * is skipped, even when a long frame crosses the entire interval. Later cues still run.
   * Use `fastened` to change a button or the closed fraction of a zip. It changes only the named
   * fastenings and lasts beyond the gesture. A pose can still drive the fastenings it sets explicitly.
   *
   *     self.act("wave", { cloth: [
   *       { time: 0, thing: "scarf", grip: "corner", bone: "right_hand" },
   *       { time: 2, thing: "scarf", release: "corner" }
   *     ] })
   */
  export type ClothCue = { readonly time: number; readonly thing: ThingName; readonly if_held?: readonly string[]; readonly until?: number } & (
    | { readonly fastened: Fastened; readonly put_on?: never; readonly take_off?: never; readonly grip?: never; readonly release?: never }
    | { readonly put_on: true; readonly take_off?: never; readonly grip?: never; readonly release?: never; readonly fastened?: never }
    | { readonly take_off: true; readonly put_on?: never; readonly grip?: never; readonly release?: never; readonly fastened?: never }
    | ({ readonly take_off?: true; readonly grip: string; readonly put_on?: never; readonly release?: never; readonly fastened?: never } & Pick<Grip, "at" | "bone" | "shift" | "strength" | "reach">)
    | { readonly release: string; readonly grip?: never; readonly take_off?: never; readonly put_on?: never; readonly fastened?: never }
  )

  /** The player or a character. */
  export interface Person extends Body {
    /** Where they look, as a direction. */
    readonly facing: Vec3
    /** Meters a second. */
    readonly speed: number
    readonly sneaks: boolean
    /** Someone who lies sees and hears nothing. */
    readonly posture: "stands" | "sits" | "lies"
    /** What they climb. */
    readonly climbs: Thing | null
    /** Whether they swim, which everybody does where the water is deeper than 1.25 m. */
    readonly swims: boolean
    /** Whether their eyes are below the water. The player dives while they sneak. */
    readonly dives: boolean
    /** What they ride in. */
    readonly vehicle: Thing | null
    /** Things in their hands and pockets, and what they wear. The last one that is not worn is in their hand, as long as it is one to be seen there. */
    readonly items: readonly Thing[]
    /** Their clothes, from the skin outwards. Hats, bags and the like are things that are `worn`, and among their `items`. */
    readonly wears: readonly Worn[]
    /** Changes all their clothes at once: `self.wear(["jeans", "tee", "jacket"])`. To take one off: `self.wear(self.wears.filter(w => w.garment !== "jacket"))`.
     * What they have on then has to be that of `wear` in their kind or an outfit of its `wardrobe`, but for the colors. */
    wear(clothes: readonly Wear[]): void
    /** Whether they have a thing, by its name or its kind. */
    has(what: ThingName | KindName): boolean
    /** Puts a thing into their pockets. What is in their hand stays there. Someone near by who had it hands it over. */
    give(what: Thing | ThingName): void
    /** Takes it out of their pockets and puts it in front of their feet. */
    drop(what: Thing | ThingName): void
    /** Whether someone or something is in their sight right now, light and walls included. */
    canSee(what: Body): boolean
    /** Shows a line of text to the player. For characters nothing happens. */
    hint(text: string): void
    /** Makes a gesture, and `at` tells what it is about: `self.act("point", { at: who })`. For a character it is a task, and the
     * player goes on meanwhile. `seconds` is for those that can go on for longer, such as hands_up. */
    act(gesture: Act, how?: { readonly at?: Body | Spot | ThingName | Vec3; readonly seconds?: number; readonly cloth?: readonly ClothCue[] }): void
    /** Carries their body another way from now on, until `stance(null)`, whatever else they do: `self.stance("block", { at: who })`. Tasks
     * go on in it: with "crawl", `goTo` crawls there. It only shows, and makes them as slow as that is. With `at` they look there and turn
     * to it. To aim with something is `aimAt`. */
    stance(how: Stance | null, more?: { readonly at?: Body | Spot | ThingName | Vec3 }): void
    /** Gets into something that `drives`, on the first seat that is free, which is that of the driver when nobody drives. The player is in it at once, and a character
     * goes there first. */
    getIn(vehicle: Thing | ThingName): void
    /** Gets out where there is room. A character stops it first when they drive. */
    getOut(): void
    /** Pushes them, in meters a second. They keep on their feet: `fall` lets a character fall. */
    push(speed: Vec3): void
    /** What they aim at, up to `far` meters away, 100 by default: for the player what is in the middle of the picture, also beyond their reach. Null for the sky. */
    aim(far?: number): Hit | null
    /**
     * Shoots with what they have in their hand, whose kind has `aim`: at once and straight to where they aim. Returns what it hit,
     * and what happens to that is up to the rule. There is a short light at the muzzle, and the hands and the view kick.
     * @example
     * const hit = player.shoot({ spread: 0.5 })
     */
    shoot(how?: Shot): Hit | null
    /** Fills what they aim with, as with a new magazine: their hands do that for `seconds`, 2.5 by default. What it changes is up to the rule. A shot breaks it off. */
    reload(how?: { readonly seconds?: number }): void
    /** Whether they do that now: `if (player.reloads) return` in the rule that shoots. */
    readonly reloads: boolean
    /** The same as `shoot` for what takes time to get there, as an arrow or a ball of paint: a new thing of a kind whose body is flying or loose and that says `most`, so many meters a second fast. Its `hit` rule tells the rest. */
    launch<K extends SpawnedKind>(kind: K, speed: number, how?: Shot & Start<K> & { readonly seconds?: number }): ThingOf<K>
  }
  export interface Shot {
    /** Degrees that it can miss by. 0 by default. */
    readonly spread?: number
    /** How hard the hands and the view kick, 1 by default and 0 for none. */
    readonly kick?: number
    /** Meters. 100 by default. */
    readonly far?: number
    /** Whether there is a light at the muzzle. true for `shoot` and false for `launch` by default. */
    readonly flash?: boolean
  }
  export type Character<S = {}> = S & Person & {
    readonly task: Task
    /** From 0 for calm to 1 for certain: how far they made out the player. */
    readonly notice: number
    goTo(where: Where | Spot | ThingName | Vec3, how?: { readonly run?: boolean; readonly sneak?: boolean }): void
    /** Stays within some meters of someone, 1.5 by default. `touch` begins at 0.8, so a chase needs less than that. */
    follow(who: Person, how?: { readonly run?: boolean; readonly sneak?: boolean; readonly distance?: number }): void
    flee(from: Person | Vec3, how?: { readonly meters?: number }): void
    /** Goes from spot to spot again and again. Without spots, those that the place gave to it. */
    patrol(spots?: readonly Spot[], how?: { readonly wait?: number; readonly run?: boolean; readonly sneak?: boolean }): void
    lookAt(what: Body | ThingName | Spot | Vec3): void
    /** Looks here and there, as someone who heard something. */
    lookAround(seconds: number): void
    /** Goes to a chair and sits down on it. They stay there until a task needs them to stand. An animal sits down where it is: `self.sit()`. */
    sit(on?: Thing | ThingName): void
    /** Gets up from a chair or from the ground. Tasks that need that do it by themselves. */
    stand(): void
    /** Falls and stays on the ground, away from `push` in meters a second, until another task lets them get up. */
    fall(how?: { readonly push?: Vec3 }): void
    /** Says a line while they go on with their task. The player reads it, and others near hear it. */
    say(text: string, how?: { readonly seconds?: number }): void
    wait(seconds: number): void
    /** Goes there and reaches out. The `use` rule runs when the hand is there, and `done` right after that, when a door only begins to open. */
    use(what: Thing | ThingName): void
    /** Gets into something that `drives` and drives it along some places, at 9 meters a second at most by default, slower in curves, and stops for whoever is in
     * its way. They stay in it at the end: `self.drive("van", ["street.corner", [12, 0, 4]])`. With `round` they go on from the first one again. */
    drive(vehicle: Thing | ThingName, along: readonly (Spot | ThingName | Vec3)[], how?: { readonly speed?: number; readonly round?: boolean }): void
    /** Goes there, bends for it as far as it takes, and has it in the hand. */
    pickUp(what: Thing | ThingName): void
    /** Puts something that they have down: where `put` in a place could have it, or right before them. */
    putDown(what: Thing | ThingName, where?: Where | Spot | Vec3): void
    /** Goes to someone and gives them something. */
    handOver(what: Thing | ThingName, to: Person | ThingName | "player"): void
    /** Throws something that they have, so that it comes down there. Its kind has to be loose. */
    throw(what: Thing | ThingName, at: Body | Spot | ThingName | Vec3): void
    /** Goes to a door and knocks on it, which others hear. */
    knock(on: Thing | ThingName): void
    /** Points what they have in their hand at someone or something from now on, also while they walk, until null. Without a task they turn there. Its kind needs `aim`. */
    aimAt(what: Body | ThingName | Spot | Vec3 | null): void
    /** Whether what they hold points there by now, so that they can `shoot` or `launch`. */
    readonly on_target: boolean
    /** Takes them out of the world, with what they have. */
    remove(): void
  }

  // ---------------------------------------------------------------------------------------------------------------
  // The world

  export interface Player extends Person {
    /** How much light falls on them, from 0 for pitch dark to 1 for a lit room. It is found out ten times a second. */
    readonly lit: number
    readonly runs: boolean
    /** What they look at and can reach. */
    readonly target: Thing | Character | null
    /** Turns their view to something at once. */
    lookAt(what: Body | ThingName | Spot | Vec3): void
    /** Lets them walk somewhere by themselves, until a key is pressed. In a cutscene they go on to the end. */
    goTo(where: Where | Spot | ThingName | Vec3, how?: { readonly run?: boolean }): void
    /** Says a line, as characters do. */
    say(text: string, how?: { readonly seconds?: number }): void
    /** Whether one of the game's own keys is held down, by its name in game.ts: `if (player.isDown("fire")) ...` in a tick. */
    isDown(key: string): boolean
    /** How far one of the game's own keys is down, from 0 to 1. A trigger of a gamepad can be down in part, and all other keys are at 0 or 1: `car.speed += player.amount("gas") * 8 * world.dt`. */
    amount(key: string): number
    /** Where the player steers, with the left stick of a gamepad or with W A S D: x from -1 at the left to 1 at the right, and y from -1 at the back to 1 ahead. For a car or a plane, with the player in the stance "drive" or "ride", which does not walk. */
    readonly stick: { readonly x: number; readonly y: number }
    /** Shakes the gamepad, from 0 to 1, for some seconds. 0.5 for 0.2 seconds by default. `shoot`, `launch` and `world.blast` do it by themselves. */
    rumble(much?: number, seconds?: number): void
  }
  export interface RenderControls {
    /** Change a declared shader parameter. Place snapshots include the values. */
    set(name: string, value: number): void
    /** Set a named capture camera. Null restores the declared view. */
    camera(name: string, pose: CameraFrame | null): void
    /** Deform every use of a dynamic mesh model in this place. Vertex count and indices stay fixed. */
    updateMesh(model: ModelName, positions: readonly Vec3[], normals?: readonly Vec3[]): void
  }
  export interface World {
    /** Set shader parameters, move a capture camera or change mesh vertices. */
    readonly render: RenderControls
    /** Seconds on the UI clock, independent of pauses and slow motion. */
    readonly uiTime: number
    /** Available width and height in layout pixels after interface scaling. */
    readonly uiSize: { readonly width: number; readonly height: number; readonly scale: number }
    /** Seconds since the place began. */
    readonly time: number
    /** Seconds of this tick. */
    readonly dt: number
    readonly place: PlaceName
    /** The state in game.ts. */
    readonly state: SharedState
    /** "play" until `win` or `lose`. */
    readonly stage: "play" | "won" | "lost"
    /** What `win` or `lose` was told. */
    readonly ending: string
    /** What the player was told with `hint`. The engine shows it for a while at the bottom of the picture, unless a screen of the game `shows` it. */
    readonly message: string | null
    /** What the use key, E, does with the thing in front of the player, such as "Take the key". The engine shows it with the key, and a dot in the middle of the picture, unless a screen of the game `shows` it. */
    readonly prompt: string | null
    /** The camera: other views, zoom, shake, focus, fade and bars. */
    readonly camera: Camera
    /** What the mouse points at in a view with a pointer: a place in the world, and the thing or the person there. `moved` is how far it went since the last tick, as shares of the picture to the right and down. */
    readonly pointer: { readonly at: Vec3 | null; readonly over: Thing | Character | null; readonly moved: readonly [right: number, down: number] } | null
    /**
     * Takes hold of the first cloth on a line, such as the one that the pointer is at, and returns it, or null when there is none. What it holds
     * stays as far away on the line as it is, and goes where the line goes. With the same name again the grip goes on.
     * @example
     * // game.ts: keys: { pinch: "click" }. In a place:
     * press({ world, key }) { if (key === "pinch") world.grip("fingers", { by: "pointer" }) },
     * release({ world, key }) { if (key === "pinch") world.release("fingers") },
     */
    grip(name: string, how: LineGrip): Thing | null
    /** Lets go what a grip of the world holds, or all of them. */
    release(name?: string): void
    readonly grips: Grips
    /** How fast time goes: 0.3 is slow motion, and 1 as always. The camera and the screens keep their own time. */
    speed(times: number, how?: { readonly seconds?: number }): void
    /** Begins a cutscene of this place. */
    play(cutscene: CutsceneName): void
    /** The cutscene that runs now. */
    readonly cutscene: CutsceneName | null
    /** Lets the player talk to someone: a dialogue from dialogues/. */
    talk(dialogue: DialogueName): void
    /** The dialogue that runs now, for a screen of your own: `ichor help dialogue`. */
    readonly dialogue: Talk | null
    /** What people say now. The engine shows it at the bottom of the picture, unless a screen of the game `shows` it. */
    readonly lines: readonly { readonly who: string; readonly text: string }[]
    thing<N extends ThingName>(name: N): ThingOf<Things[N] & KindName>
    /** All things of a kind. Those that were removed are not among them. */
    all<K extends KindName>(kind: K): readonly ThingOf<K>[]
    /**
     * Brings a new thing or character into the world, and returns it. Where it goes is told as in `put`, but `in` alone is another
     * free place of the area each time, and a point is taken as it is. Its `start` rule runs at once. The kind says with `most` how many
     * of it there can be. When as many are there already, the oldest one that flies or has `seconds` goes. Without such a one, or when
     * there is no room, the rule ends here with a mistake that tells so.
     * @example
     * // kinds/drone.ts has most: 6, and kinds/shard.ts has most: 40.
     * const drone = world.spawn("drone", { in: "yard", state: { health: 3 } })
     * drone.goTo("yard.middle")
     * world.spawn("shard", { at: self.at, speed: [world.random(-2, 2), 3, world.random(-2, 2)], seconds: 5 })
     */
    spawn<K extends SpawnedKind>(kind: K, where: Where & Start<K, SpawnedKind> & Spawned): ThingOf<K>
    /**
     * What a straight line meets first: a thing, someone, or the level. It goes to a point, to something, or along a direction. What
     * it begins at is not in its way, and thin things are in nobody's.
     * @example
     * const wall = world.ray(self, { along: self.facing, meters: 20 })
     * const clear = world.ray(self, player)?.what?.is_player === true
     */
    ray(from: Body | Vec3, to: Body | ThingName | Spot | Vec3 | { readonly along: Vec3; readonly meters?: number }, how?: { /** What else is not in its way. */ readonly past?: Body | readonly Body[]; /** false for a line that goes through people. */ readonly people?: boolean }): Hit | null
    /** All solid things and people up to so many meters from a point or from something, the nearest first: `world.near(self, 5, "drone")` for those of one kind. */
    near(at: Body | Spot | Vec3, meters: number): readonly Met[]
    near<K extends KindName>(at: Body | Spot | Vec3, meters: number, kind: K): readonly ThingOf<K>[]
    /** A blast: loose things fly away from it, characters fall, and the player is pushed, less so farther away. Walls and what stands are a cover. Returns all that it reached. */
    blast(at: Body | Spot | Vec3, how: { readonly meters: number; /** Meters a second at its middle. */ readonly speed: number }): readonly Met[]
    /** Whether someone or something is in an area. */
    isIn(what: Body, area: AreaName): boolean
    /** A place in the world for a spot. */
    at(where: Spot | ThingName): Vec3
    /** A number from 0 to 1, or from `low` to `high`. It is the same in every run of a test. */
    random(low?: number, high?: number): number
    pick<T>(list: readonly T[]): T
    /** Makes a sound at a place. */
    sound(name: SoundName, at: Vec3 | Spot, how?: Loudness): void
    /**
     * Changes the music to a sound file, softly within 2 seconds or as many as `seconds` says. null ends it. It is for the player alone,
     * has no place, and begins again at its end. All files are played equally loud: with `loud` 1 it is a voice beside the player.
     */
    music(name: RecordingName | null, how?: { readonly loud?: number; readonly seconds?: number }): void
    /** Lets sparks, dust or the like come out of a place, once: `world.effect("dust", at, { size: 2 })`. `ichor help effects` lists them all. */
    effect(name: EffectName, at: Vec3 | Spot, how?: EffectLook): void
    /** Lux at a point, with all lamps as they were after the last tick. A lit room has 100, a street at night 5, and moonlight 0.2. */
    light(at: Vec3): number
    win(text?: string): void
    lose(text?: string): void
    /** Goes to another place, at its start or at a spot in it. The player keeps what they carry, and `state` goes on. A place begins anew each time, so what has to last goes into `state`. */
    goTo(place: PlaceName, how?: { readonly at?: Spot }): void
    /** Begins this place anew, with `world.state` and the things of the player as they were when they came to it. */
    restart(): void
    /** Capture the simulation now as an opaque string. Physics defaults to exact when paused and lightweight during play. */
    snapshot(options?: { readonly exact?: boolean }): string
    /** Validate a snapshot and resume it at the end of this tick. Storage and device controls are independent. */
    restore(snapshot: string): void
    /** Run after the current tick's rules, before a pending restore or restart. */
    atEnd(run: () => void): void
    /** What texts/ has in the language of the player: `world.texts.found_key`. `ichor help texts` tells how. */
    readonly texts: Texts
    /** The active modal screen, or null. */
    readonly modal: ScreenName | null
    readonly paused: boolean
    /** Pause the simulation and give one modal screen exclusive input. */
    openScreen(name: ScreenName): void
    closeScreen(): void
    /** Ends the program. In a test nothing happens. */
    quit(): void
    /** Another time of day or weather, or parts of one. */
    look(look: LookName | Look): void
    /** Adds a line to what `try` and `run` tell. */
    log(...what: readonly unknown[]): void
  }
  export interface CameraFrame {
    readonly eye: Vec3
    readonly turn: number
    readonly down: number
    readonly roll?: number
    readonly fov: number
  }
  export interface Capture extends CameraFrame {
    /** Width and height in pixels. */
    readonly size: readonly [number, number]
    /** Update every N rendered frames, default 1. */
    readonly every?: number
    /** Render objects whose layers intersect this mask. Default all. */
    readonly mask?: number
    /** Keep the side where dot(normal, point) + offset >= 0. */
    readonly clip?: readonly [number, number, number, number]
  }
  /**
   * The camera, as `world.camera`. `seconds` is how long the way there takes, for whoever plays: slow motion does not make it longer.
   * @example
   * world.camera.show("above", { far: 25, seconds: 2 })
   * world.camera.shake(1, { seconds: 0.4 })
   * world.camera.focus("safe"); self.after(2, "look_away")   // later: world.camera.focus(null)
   * world.camera.fade("#000000", { seconds: 0.5 })           // and back: world.camera.fade(null)
   * world.camera.show("angle", { at: "lamp", far: 3 })       // looks at a thing and not at the player
   */
  export interface Camera {
    /** Direct the perspective camera in meters and degrees. Vertical fov is between 0 and 180. Call each tick for animated shots. Pass null to return to the current view. */
    frame(pose: CameraFrame | null): void
    /** Layout pixels from top left, or null outside the frame. Uses the camera before shake. */
    project(point: Vec3): Vec2 | null
    /** World ray through layout pixels, with a unit direction. */
    ray(x: number, y: number): { from: Vec3; way: Vec3 }
    readonly view: View
    /** With `view: "angle", pointer: false`, degrees the mouse or right stick looked right and up this tick, and wheel travel (negative for nearer). Otherwise null. */
    readonly input: { readonly right: number; readonly up: number; readonly wheel: number } | null
    /** The way that it looks in the views from outside, in degrees. */
    readonly turn: number
    /** How many degrees it looks down there, and from how many meters away. */
    readonly down: number
    readonly far: number
    readonly at: Vec3
    /**
     * Goes to another view, or to the same one with other numbers. They are those of `camera_far` and so on in game.ts. 1 second by default, and 0 cuts.
     * `at` is what "above", "angle" and "side" look at in place of the player.
     */
    show(view: View, how?: { readonly seconds?: number; readonly far?: number; readonly turn?: number; readonly down?: number; readonly fov?: number; readonly at?: Body | ThingName | Spot | Vec3 }): void
    /**
     * Turns such a view around what it looks at by so many degrees, clockwise and up over it, at once and without a cut. For a mouse in a `tick`:
     * `if (player.isDown("turn") && world.pointer) world.camera.orbit(-world.pointer.moved[0] * 220, world.pointer.moved[1] * 90)`
     * In an angle view of the player, `frame` sets the distance, height above their feet and optional offset to camera right in meters. Walls shorten the distance.
     */
    orbit(turn: number, up?: number, frame?: { readonly far: number; readonly height: number; readonly right?: number }): void
    /** 2 shows everything twice as large, and 1 ends it. */
    zoom(times: number, how?: { readonly seconds?: number }): void
    /** 1 is a door that slams near by, and 3 an explosion. It fades by itself. */
    shake(much?: number, how?: { readonly seconds?: number }): void
    /** Keeps something sharp while the rest goes soft, until null ends it. `blur` is how soft, from 0 to 1. */
    focus(what: Body | ThingName | Spot | Vec3 | null, how?: { readonly seconds?: number; readonly blur?: number }): void
    /** Fades the world to a color. The screens of the game stay in front of it. null brings the world back. */
    fade(color: Color | null, how?: { readonly seconds?: number }): void
    /** Black bars at the top and the bottom. Cutscenes have them by themselves. */
    bars(on: boolean, how?: { readonly seconds?: number }): void
  }
  /** The dialogue of now, for a game that draws it by itself in ui/dialogue.tsx. */
  export interface Talk {
    /** The label of who speaks, or "" for a narrator, and who that is. */
    readonly who: string
    readonly by: ThingName | "player" | null
    readonly text: string
    /** Empty until the last line was said. */
    readonly choices: readonly { readonly text: string; choose(): void }[]
    next(): void
  }
  /**
   * Per-game JSON storage. Read and write in callbacks. Tests, bots and replays have isolated memory stores.
   * Keys use 1 to 96 ASCII letters, digits, _ or -. Each write replaces one value atomically.
   * @example
   * import { storage } from "ichor"
   * storage.write("profile", { unlocked: ["harbor"], best: 12 })
   * const profile = storage.read("profile")
   * storage.write("run", world.snapshot())
   * const run = storage.read("run")
   * if (typeof run === "string") world.restore(run)
   */
  export const storage: Storage
  export interface Storage {
    /** Returns a fresh value, or undefined for a missing key. Invalid JSON and I/O errors throw. */
    read(key: string): Data | undefined
    /** Optional metadata (up to 8192 characters of JSON) is readable without loading the body. */
    write(key: string, value: Data, options?: { readonly metadata?: Data }): void
    /** Removing a missing key succeeds. */
    remove(key: string): void
    /** All keys, in alphabetical order. */
    list(): string[]
    /** Metadata for all keys, newest first. */
    entries(): StorageEntry[]
  }
  export interface StorageEntry {
    readonly key: string
    readonly metadata: Data
    /** UTC modification time in ISO 8601 format, or null in memory. */
    readonly modified: string | null
  }
  /** Player screenshots, separate from JSON storage. Names follow the same rules as storage keys. */
  export const thumbnails: {
    /** Request a 320 x 180 capture. Only the latest outstanding request is kept. */
    capture(name: string): void
    /** Image source or null. Screens refresh available images when a place or modal opens. */
    get(name: string): string | null
    remove(name: string): void
  }

  /** Live audio gains from 0 to 1. Changes last for this session. */
  export const audio: Audio
  export interface Audio {
    volume: number
    music: number
    speech: number
    effects: number
  }
  export type Upscaling = "auto" | "ultra_performance" | "performance" | "balanced" | "quality" | "native"
  export type Detail = "auto" | "low" | "high"
  /** Options needed before the renderer opens. Return them from game.display(). */
  export interface Display {
    /** "auto" or a pixel size such as "1920x1080". */
    resolution?: string
    detail?: Detail
    upscaling?: Upscaling
    photo_look?: boolean
  }
  /** Live rendering controls and device capabilities. */
  export const graphics: Graphics
  export interface Graphics {
    upscaling: Upscaling
    frame_generation: "auto" | "off" | "on"
    photo_look: boolean
    full_screen: boolean
    camera_shake: boolean
    readonly resolution: string
    readonly resolutions: readonly string[]
    readonly detail: Detail
    readonly upscaler: string
    readonly supportsFrameGeneration: boolean
    readonly supportsPhotoLook: boolean
    readonly rejectedUpscaling: Upscaling | null
  }
  /** Text language and layout controls. */
  export const ui: InterfaceControls
  export interface InterfaceControls {
    /** Scale of all screens, from 0.7 to 1.4. */
    scale: number
    /** Subtitle scale from 0.5 to 2. */
    subtitles: number
    language: Language
    readonly languages: readonly Language[]
  }
  /**
   * Input controls and bindings. Sensitivities range from 0.1 to 5.
   * @example
   * import { input } from "ichor"
   * input.bind("use", "f")
   * input.bind("jump", "pad_y")
   * const prompt = `${input.keys.use} to open`
   */
  export const input: InputControls
  /** One controller on this device. All connected controllers are available together, even offline. */
  export interface LocalGamepad {
    /** Use the ID to track a controller as the list changes. IDs can be reused after unplugging. */
    readonly id: number
    readonly make: "xbox" | "playstation" | "nintendo"
    /** Buttons pressed since the previous frame, including short taps. */
    readonly pressed: readonly (Button | "pad_menu")[]
    readonly down: readonly (Button | "pad_menu")[]
    /** Stick axes from -1 to 1, right and up positive. */
    readonly left: readonly [number, number]
    readonly right: readonly [number, number]
    /** Left and right trigger amounts from 0 to 1. */
    readonly pulls: readonly [number, number]
  }
  export interface InputControls {
    mouse_speed: number
    invert_look: boolean
    stick_speed: number
    invert_stick: boolean
    rumble: boolean
    /** Inputs before merging gamepads or translating key names to game actions. */
    readonly keyboard: { readonly pressed: readonly string[]; readonly down: readonly string[] }
    readonly gamepads: readonly LocalGamepad[]
    /** Which controller drives built-in controls. "auto" follows the last used pad. Set a pad ID, or null to handle all pads yourself. */
    primaryPad: "auto" | number | null
    readonly device: "keys" | "xbox" | "playstation" | "nintendo"
    readonly actions: readonly string[]
    readonly keys: KeyNames
    readonly bindings: { readonly keys: Readonly<Record<string, string>>; readonly buttons: Readonly<Record<string, string>> }
    bind(action: string, key: Key | Button): void
    resetBindings(): void
    /** Capture the next key or gamepad button while a screen has focus. null cancels. */
    capture(action: string | null): void
    readonly capturing: string | null
  }
  /** The names of keys or buttons for a text. Those of the game's own keys are there too: `input.keys["torch"]`. `walk` is all four that walk, such as "W A S D" or "left stick", and `look` is "mouse" or "right stick". */
  export type KeyNames = { readonly [action in "walk" | "look" | "forward" | "back" | "left" | "right" | "run" | "sneak" | "jump" | "use" | "throw"]: string } & { readonly [own: string]: string }
  export type Language = keyof Languages & string
  type Text = string | ((...given: never[]) => string)
  type AllTexts<T> = { readonly [K in keyof T]: T[K] extends string ? string : T[K] }
  export interface MainTexts<T> { readonly texts: T }
  /** What `world.texts` has. */
  export type Texts = TextFile extends { readonly texts: MainTexts<infer T> } ? T : {}
  /**
   * All texts of the game in its first language, the default export of texts/en.ts, or of the file for another language.
   * @example
   * export default texts({
   *   begin: "Begin",
   *   found: (count: number) => `${count} of 3 found`,
   * })
   * // Then world.texts.begin and world.texts.found(2). label: ({ world }) => world.texts.key in a kind.
   */
  export function texts<const T extends Readonly<Record<string, Text>>>(all: T): MainTexts<AllTexts<T>>
  /**
   * The same texts in another language, the default export of a file in texts/ with the short name of that language. Use `ui.language` to switch languages. For ja, zh, zh_tw and ko run `uv run tools/fonts.py GAME` in the engine's folder, which makes a font with the letters that these texts have.
   * @example
   * // texts/fr.ts
   * export default translation({
   *   begin: "Commencer",
   *   found: count => `${count} sur 3`,
   * })
   */
  export function translation(all: Texts): Translation
  export interface Translation { readonly translation: true }

  export type LookName = "clear" | "noon" | "golden" | "dusk" | "night" | "overcast" | "rain"
  /** The sky, the weather and the camera. What it leaves out is that of `from`, or stays as it is. */
  export interface Look {
    readonly from?: LookName
    /** Degrees above the horizon, below 0 for dusk and night, and the direction that it is in. */
    readonly sun?: { readonly height?: number; readonly heading?: number }
    /** From 0 for a clear sky to 1. */
    readonly clouds?: number
    /** 0.0003 is clear air, 0.002 a haze over a street, and 0.02 a fog that hides what is 100 m away. */
    readonly fog?: number
    /** From 0 to 1. */
    readonly rain?: number
    /** How wet the ground is, from 0 to 1. */
    readonly wet?: number
    /** Meters a second. */
    readonly wind?: number
    /** Steps of the camera beside what it finds by itself: 1 is twice as bright, -1 half as bright. It changes the picture, and not what characters see. */
    readonly exposure?: number
    /**
     * A fixed factor from the light to the picture, in place of the one that the camera finds by itself, for a place that shall get darker when its
     * lamp is covered. `ichor do state` tells the one that the camera has now as `exposed`. 0 lets it find its own again.
     */
    readonly exposed?: number
    /**
     * How far the camera gets used to the dark, from 0 to 1, and 0.5 by default. With 1 a room with one candle looks nearly as light as one
     * with its lamps on. With 0 it is as dark as it is, so that a flashlight, a lamp and the dark itself matter in the game. Characters see
     * the same either way.
     */
    readonly adapts?: number
    /** From 0 to 1, how yellow lamps are. */
    readonly warmth?: number
    /** How strong all lamps are, 1 by default and 0 for a power cut. */
    readonly lamps?: number
    /**
     * What one hears of the outside. By itself a place sounds like what is there: a `base` with `outside: "town"` has far traffic and cars, and open ground
     * has birds by day, crickets and an owl at night, wind in its trees, and its lakes, rivers and sea from where they are. A word is for a place
     * that shall sound like another one, and "none" is silence. Rain and wind are heard as strong as they are here, except with "none".
     * `ichor help outside` has more.
     */
    readonly outside?: "town" | "country" | "forest" | "sea" | "none"
    /** How loud the outside is, with its rain and wind: 1 by default, 0.5 is 6 dB quieter, and 0 is silence. Characters hear steps through less of it. */
    readonly outside_loud?: number
  }

  // ---------------------------------------------------------------------------------------------------------------
  // Places

  /**
   * A place, the default export of a file in places/. Things are put by relations, and the engine works out where that is. It
   * refuses what does not fit.
   * @example
   * export default place({
   *   base: "honore",
   *   look: "night",
   *   areas: { office: room("4x3 m", { north_of: "bar", door_to: "bar" }) },
   *   things: {
   *     safe: put("safe", { in: "office", against: "north" }),
   *     ledger: put("ledger", { on: "safe" }),
   *     guard: put("guard", { at: "bar", patrol: ["bar", "terrace", "office.door"] }),
   *   },
   *   start: "street.south",
   *   goal: ({ player, world }) => player.has("ledger") && world.isIn(player, "street"),
   * })
   */
  export function place(def: PlaceDef): PlaceKind
  export interface PlaceKind { readonly place: true }
  export interface PlaceDef {
    /** A scene to build on. Without one there is open ground: that of `land`, or 60 x 60 m of level grass with hills in the distance. */
    base?: BaseName
    /** Contact boxes for cloth in the fixed scenery of the base. Leave out to use its meshes, or use [] for no contacts with the scenery.
     * Each box has a center and full size in meters, a clockwise turn in degrees and friction from 0 to 1. Placed objects keep their own shapes. */
    clothBoxes?: readonly { readonly at: Vec3; readonly size: Vec3; readonly turn?: number; readonly rough?: number }[]
    /** The open ground of a place without a `base`: its shape, its water and what grows on it. */
    land?: Land
    /**
     * What of the base is taken away: single things such as "square.lamp_post_2", or all of a kind in an area, as "bar.tables" and
     * "square.trees". What stands in none of the areas is "elsewhere.trees". What stands on them goes too. `ichor plan square` draws them with their names, and `ichor help honore` lists them.
     */
    without?: readonly SceneryName[]
    /** The sky and the weather. What one hears of the outside goes by it too: `ichor help outside`. */
    look?: LookName | Look
    /** A sound file that plays as music, as `world.music` has it. It goes on over a change of places when both ask for the same. */
    music?: RecordingName
    areas?: Readonly<Record<string, Area>>
    things: Readonly<Record<string, Put>>
    /** Where the player begins, and where they look. On a `land` the height of a point counts from the ground there. */
    start: Spot | { readonly at: Spot | Vec3; readonly facing?: Facing }
    /**
     * The game is won at the first moment that this is true, and the world stops then. For last words or a last look, let a rule
     * keep the time when all is done and let the goal be true some seconds later. `try` calls a place unproven until a test wins it as a player would, without changing states, putting things somewhere or calling `win`.
     */
    goal?: (e: Event) => boolean
    /** Another view for this place than that of game.ts. */
    view?: View
    /**
     * The cameras of the view "fixed", one for each area: where the player goes into an area, the picture cuts to its camera. One that looks at
     * "player" turns with them. `cameras: { hall: { look: "player", from: "hall.north", up: 2.3 }, office: { look: "desk", from: 40, size: "wide" } }`
     */
    cameras?: { readonly [A in AreaName]?: CameraPlace }
    on?: {
      start?(e: Event): void
      tick?(e: Event): void
      enter?(e: Event & { readonly who: Person; readonly area: AreaName }): void
      leave?(e: Event & { readonly who: Person; readonly area: AreaName }): void
      /** One of the game's own keys goes down. */
      press?(e: Event & { readonly key: string }): void
      /** The player clicks into the world with the pointer: at a place, and on what is there. It comes after the `click` rule of that. */
      click?(e: Event & { readonly at: Vec3 | null; readonly what: Thing | Character | null }): void
      /** It is let go, after so many seconds. */
      release?(e: Event & { readonly key: string; readonly seconds: number }): void
    }
  }
  export interface Put { readonly put: KindName }
  /**
   * Puts a thing or a character of a kind into a place. A model of assets/ or the library can go there by its name too, without a file
   * in kinds/: it stands still, is solid, and has no rules. `ichor help models` lists them.
   */
  export function put<K extends KindName>(kind: K, where: Where & Start<K> & Going<K>): Put
  type Start<K extends KindName, I extends KindName = KindName> = { /** What of its state is different at first from that in its kind: `put("jar", { on: "shelf", state: { holds: "flour" } })`. */ readonly state?: Partial<StateOf<K>> } & (Kinds[K] extends CharacterKind<infer _> ? { readonly patrol?: readonly Spot[]; readonly wait?: number; /** What they come with: `items: ["hat", "blaster"]`. The last one that is not worn is in their hand. */ readonly items?: readonly I[] } : {})
  /** What a place can tell about a thing beside where it goes at first. */
  type Going<K extends KindName> = Kinds[K] extends CharacterKind<infer _> ? {} : {
    /** Points that it goes through by itself, from where it is put: see `travel` of its kind. */
    readonly way?: readonly (Spot | Vec3)[]
    /** Says that it does not show at first, so that nothing is thought to stand there. Its `pose` can show it later. */
    readonly hidden?: true
  }
  /** What `spawn` can tell beside where it goes. */
  export interface Spawned {
    /** A name of its own, such as "boss". Without one it is called after its kind, as in "drone_7". `names: ["boss"]` in its kind lets `world.thing("boss")` find it. */
    readonly name?: string
    /** Meters a second that it begins with, for what is loose or flies. */
    readonly speed?: Vec3
    /** It goes by itself after so many seconds. */
    readonly seconds?: number
    /** Where its top looks, for what lies on a surface: `{ at: hit.at, up: hit.normal }`. */
    readonly up?: Vec3
  }
  export type Facing = Direction | ThingName | Spot | "wall" | "middle" | number
  export interface Where {
    /** In an area, anywhere that it fits. */
    readonly in?: AreaName
    /** On top of a thing or a surface, or inside a thing whose `top` is below its height, as in an open safe. */
    readonly on?: ThingName | SurfaceName
    /** With its back to a wall of the area, at the free place nearest to the middle of that. */
    readonly against?: Direction
    /** In a corner of the area. */
    readonly corner?: "north_east" | "south_east" | "south_west" | "north_west"
    /** Beside something, as near as it fits. What `stands` on a "wall" hangs at the height of a neighbor that hangs there, unless `height` tells another one. */
    readonly next_to?: ThingName | SurfaceName | Spot
    /** At a spot, or at a point of the world, which can be above the floor. On a `land` the height of a point counts from the ground there. */
    readonly at?: Spot | Vec3
    /** In a doorway, as a door is: "office.door". */
    readonly fills?: Spot
    /** Which side of `next_to`. Left and right are those of someone who faces its front. */
    readonly side?: Direction | "left" | "right" | "front" | "behind"
    /** Meters between it and `next_to`, or from the wall. */
    readonly gap?: number
    /** Meters above the floor, for what hangs on a wall or, with `at`, from the ceiling. */
    readonly height?: number
    /** Meters from the middle along the wall or the surface, to the right as one faces it. */
    readonly shift?: number
    /** Where its front looks. Away from the wall by default. What stands on a counter is used from the side that it is told to face. */
    readonly facing?: Facing
  }
  export type Area = Room | Zone
  export interface Room { readonly room: string }
  export interface Zone { readonly zone: true }
  /**
   * A new room with walls, a floor, a ceiling and a lamp. The size is that of the floor inside, west to east and north to south. It
   * stands beside an area or another room, or by itself at a point of a street, a square or open ground, where it takes away the
   * lamp posts and trees that are in it. Rooms beside each other make a house.
   * @example
   * areas: {
   *   shop: room("8x6 m", {
   *     at: [-26, 2], turn: 10,
   *     door_to: { to: "square", side: "east" },
   *     windows: [{ side: "east", wide: 3, high: 2, low: 0.4 }, "south"],
   *     outside: "brick", roof: "hip",
   *   }),
   *   kitchen: room("4x6 m", { west_of: "shop", door_to: { to: "shop", wide: 1.6, high: 2.3 }, outside: "brick", roof: "hip" }),
   * }
   */
  export function room(size: `${number}x${number} m`, how: RoomDef): Room
  export interface RoomDef {
    readonly north_of?: AreaName
    readonly east_of?: AreaName
    readonly south_of?: AreaName
    readonly west_of?: AreaName
    /** The point of the ground that its middle is at, for a room by itself. With it `turn` are degrees clockwise. */
    readonly at?: readonly [x: number, z: number]
    readonly turn?: number
    /** The area that a doorway leads to. With a size it can be a wide opening between two rooms: `{ to: "hall", wide: 2.5 }`. */
    readonly door_to?: AreaName | Doorway | readonly (AreaName | Doorway)[]
    /** Meters along the shared wall, from its middle to the east or south. */
    readonly shift?: number
    readonly height?: number
    /** Materials, by name or color. Walls and the ceiling are painted by default, and a color such as "#b9c8c4" is that of the paint. */
    readonly walls?: string
    /** What the walls are of on the outer side, where people see the house. That of `walls` by default. */
    readonly outside?: string
    /** Flat by default. */
    readonly roof?: RoofShape | Roof
    readonly floor?: string
    readonly ceiling?: string
    /** Which way the boards or the tiles of the floor are laid, by the walls that the area names so: "north_south" by default. */
    readonly boards?: "north_south" | "east_west"
    /** What skirting boards and the frames of doors and windows are of: white paint in a painted room. A room of brick, concrete or tiles has no skirting boards, and its frames are oak. */
    readonly trim?: string
    /** How bright its lamp is in lux on the floor, 150 by default, and 0 for a dark room. */
    readonly light?: number
    /** Windows to the outside. A direction alone puts usual ones along that wall, and with a size it is one window, as for the front of a shop. */
    readonly windows?: readonly (Direction | Window)[]
  }
  export interface Doorway {
    readonly to: AreaName
    /** The wall that it is in, and meters along that from its middle to the east or south. By default it is where there is room. */
    readonly side?: Direction
    readonly shift?: number
    /** 0.9 and 2.1 by default. The doors of the library are for that. */
    readonly wide?: number
    readonly high?: number
  }
  export interface Window {
    readonly side: Direction
    /** 1.2 by default. A wide one has bars about every 1.3 m. */
    readonly wide?: number
    /** Meters from its lower to its upper edge, 1.2 by default, and from the floor to its lower edge, 0.9 by default. */
    readonly high?: number
    readonly low?: number
    /** Meters along the wall, from its middle to the east or south. By default it is near to the middle and leaves room for the doorway. */
    readonly shift?: number
  }
  /** A gable roof leans to two sides, and a hip roof to all four. The ridge goes along the longer side of the room. */
  export type RoofShape = "flat" | "gable" | "hip"
  export interface Roof {
    readonly is: RoofShape
    /** A material or a color. Gray slate by default. */
    readonly of?: string
    /** Degrees that it leans, 35 by default. */
    readonly pitch?: number
    /** Meters that it sticks out over the walls, 0.35 by default. */
    readonly eaves?: number
  }
  /** Water with walls around it that stand on the floor of a room or on the ground. Between its corners it is full of water that is `deep` meters high, 1.4 by default. Whoever gets over the walls swims, and things in it float. */
  export function pool(from: readonly [x: number, z: number], to: readonly [x: number, z: number], how?: {
    readonly deep?: number
    /** The material of the walls, "tiles" by default, or null for no walls, such as in a room that is full of water. */
    readonly walls?: string | null
    readonly spots?: Readonly<Record<string, readonly [x: number, z: number]>>
  }): Zone
  /** A part of the ground with a name, between two corners: x and z. */
  export function zone(from: readonly [x: number, z: number], to: readonly [x: number, z: number], spots?: Readonly<Record<string, readonly [x: number, z: number]>>): Zone

  /** What ground is covered with. Steep parts of all of them are rock, and shores are sand or pebbles. */
  export type Ground = "grass" | "soil" | "rock" | "sand" | "snow" | "gravel" | "forest" | "pebbles"
  /**
   * Open ground with a shape, in place of a `base`. Its middle is at x 0 and z 0, and north is -z. Each feature is an area with the
   * spots middle, north, east, south and west, and lines have start and end too, so things, people and the start can be put there:
   * `{ at: "lake.south" }`. The shape comes from all features in their order: a later one lies on those before it.
   * @example
   * export default place({
   *   land: {
   *     size: 200, rough: 2, beyond: "hills",
   *     features: {
   *       hill: { is: "hill", at: [-50, -40], wide: 80, high: 14 },
   *       lake: { is: "lake", at: [30, -30], wide: 60, deep: 4 },
   *       yard: { is: "level", at: [0, 20], wide: 12 },
   *       trail: { is: "path", along: [[0, 80], [4, 40], [0, 27]] },
   *     },
   *     plants: {
   *       grass: { grow: "grass" },
   *       wood: { grow: "spruce", in: "hill", every: 6 },
   *       reeds: { grow: "reeds", in: "lake" },
   *     },
   *   },
   *   areas: { cabin: room("5x4 m", { door_to: "yard", windows: ["north"] }) },
   *   things: { crate: put("wooden_crate", { at: "hill" }) },
   *   start: "trail.start",
   * })
   */
  export interface Land {
    /** Meters along each side, from 20 to 1000. Nobody gets past its end, and what is `beyond` goes on to the horizon. */
    readonly size: number
    /** Grass by default. */
    readonly ground?: Ground
    /** Meters that the ground rolls up and down by itself, 0 by default. */
    readonly rough?: number
    /** Another number makes other hills and puts plants elsewhere. */
    readonly seed?: number
    /** What is behind the end of the land, hills by default. With "sea" the land is an island whose water is at a height of -1. */
    readonly beyond?: "hills" | "mountains" | "flat" | "sea"
    /** Snow lies above this height. */
    readonly snow?: number
    /** The height of the ground in meters at a point, for a shape of your own in place of `rough`. Features lie on top of it. */
    readonly height?: (x: number, z: number) => number
    readonly features?: Readonly<Record<string, Feature>>
    readonly plants?: Readonly<Record<string, Plants>>
  }
  type OnLand = readonly [x: number, z: number]
  /** Meters over which it goes over into the ground around it are `soft`. */
  type Lies = { readonly wide?: number; readonly soft?: number }
  export type Feature =
    | ({ readonly is: "hill"; readonly at: OnLand; readonly high?: number } & Lies)
    | ({ readonly is: "valley"; readonly along: readonly OnLand[]; readonly deep?: number } & Lies)
    /** A level square with sides of `wide`. New rooms stand on one: `room("5x4 m", { door_to: "yard" })`. */
    | ({ readonly is: "level"; readonly at: OnLand; readonly height?: number; readonly of?: Ground } & Lies)
    /** Its water is about as high as the lower ground around it, or at `height`. */
    | ({ readonly is: "lake"; readonly at: OnLand; readonly deep?: number; readonly height?: number } & Lies)
    /** It runs from the first point to the last one and never uphill. */
    | ({ readonly is: "river"; readonly along: readonly OnLand[]; readonly deep?: number } & Lies)
    /** Open water on one side of the land, whose shore is `from` meters away from the middle. `soft` is how wide the beach is. */
    | ({ readonly is: "sea"; readonly side: Direction; readonly from?: number; readonly deep?: number; readonly height?: number } & Lies)
    /** The ground on one side of the line is `high` meters higher, and gets lower again `wide` meters behind it. */
    | ({ readonly is: "cliff"; readonly along: readonly OnLand[]; readonly side: Direction; readonly high?: number } & Lies)
    /** Trodden soil, or a road of gravel. Both follow the ground, and nothing grows on them. */
    | ({ readonly is: "path" | "road"; readonly along: readonly OnLand[]; readonly of?: Ground } & Lies)
    /** Steps from one point to another, as high as the ground at both ends. `of` is a material. */
    | ({ readonly is: "steps"; readonly along: readonly [OnLand, OnLand]; readonly of?: string } & Lies)
    /** Another cover on a round piece of ground. */
    | ({ readonly is: "patch"; readonly at: OnLand; readonly of: Ground } & Lies)
    /** Posts with two rails, or a wall of stones, that follow the ground. `of` is a material. */
    | ({ readonly is: "fence" | "wall"; readonly along: readonly OnLand[]; readonly high?: number; readonly of?: string } & Lies)
  /**
   * Plants or stones that stand in many places, by a rule. They keep away from water, ways, steep rock, rooms and the start by
   * themselves, and lean in the `wind` of the look. Trunks, rocks and boulders are solid, and one walks over stones.
   */
  export interface Plants {
    readonly grow: "grass" | "tall_grass" | "flowers" | "clover" | "fern" | "reeds" | "bush" | "oak" | "birch" | "pine" | "spruce" | "rocks" | "boulders" | "stones"
    /** Features that they grow in, or none for everywhere. */
    readonly in?: string | readonly string[]
    /** Two corners of the ground that they grow in. */
    readonly from?: OnLand
    readonly to?: OnLand
    /**
     * Meters between two of them. Each kind has a number of its own by default, such as 0.3 for grass and 7 for spruces. 1.5 is the least for trees, and 0.15
     * for others. At most 60,000 can stand in a place for each of these rules, except of grass and tall_grass.
     */
    readonly every?: number
    /** How large they are at least and at most beside their usual size, [0.8, 1.2] by default. */
    readonly size?: readonly [least: number, most: number]
    /** Meters that they keep away from features: `{ yard: 4 }`. */
    readonly away_from?: Readonly<Record<string, number>>
    /** From 0 for even to 1 for groups with open ground between them. */
    readonly groups?: number
    /** Whether trees are a dense forest. Those with others on all sides are slender then, with bare trunks below, and those at its edge have branches down to the ground, as all have without it. */
    readonly dense?: boolean
    /** The color of the blossoms of flowers, or of the leaves of others. */
    readonly color?: string
  }

  // ---------------------------------------------------------------------------------------------------------------
  // Cutscenes and dialogues

  /**
   * Where a camera is, told by what it looks at. It turns with what moves, and stands still unless it follows.
   * @example
   * { look: "guard", size: "face", from: 20 }                    // a close-up, a little from their right
   * { look: "guard", over: "player" }                            // over the shoulder of the player
   * { look: "safe", from: "office.south", up: 1.4 }              // from a spot, at a height above the floor
   * { look: "guard", size: "body", from: "behind", follow: true } // it goes along behind the guard
   */
  export interface CameraPlace {
    /** Someone, whose face it is then, a thing, a spot or a point. */
    readonly look: ThingName | "player" | Spot | Vec3
    /** How much of that fills the picture: the face, down to the chest, the whole body, or them and what is around. "chest" for someone, or else "wide". */
    readonly size?: "face" | "chest" | "body" | "wide"
    /**
     * Where from: a side of what it looks at, degrees clockwise from its front (30 by default, 90 is its right side), or a spot or a point that
     * the camera stands at. `size` and the lens tell how far away it is, and at a spot `size` tells the lens.
     */
    readonly from?: "front" | "front_right" | "front_left" | "right" | "left" | "behind" | number | Spot | ThingName | Vec3
    /** From behind the shoulder of someone, in place of `from`. */
    readonly over?: ThingName | "player"
    /** Which shoulder, "right" by default. For the answer take the other one of the other person, so that both stay on their side of the picture. */
    readonly shoulder?: "left" | "right"
    /** Meters higher than what it looks at, or above the floor at a spot, where it is 1.6 by default. */
    readonly up?: number
    /** Degrees that it takes in from top to bottom. Small numbers are long lenses. */
    readonly fov?: number
    /** Whether the camera goes along with what it looks at. */
    readonly follow?: boolean
  }
  /** A line and who says it. null is a narrator. */
  export type Line = readonly [who: ThingName | "player" | null, text: string]
  /**
   * A cutscene, the default export of a file in cutscenes/. `world.play` begins it. The world goes on, but the player can do nothing, and the
   * screens of the game are hidden. The space key skips it: then all of it happens at once and unseen, so that the world is the same after it.
   * `ichor try` plays each one and tells of cameras in walls and of what hides what they look at. `ichor do strip cutscene=opening` makes one
   * picture of all shots. Bots skip it, and bot.watch() lets it run.
   * @example
   * export default cutscene({
   *   place: "cafe",
   *   shots: [
   *     { camera: { look: "bar", from: "street.south", up: 3 }, to: { look: "bar", from: "street.north", up: 1.6 }, seconds: 5, says: [null, "Two in the morning."] },
   *     { camera: { look: "guard", size: "body", from: 30 }, do: ({ world }) => world.thing("guard").goTo("bar"), until: ({ world }) => world.isIn(world.thing("guard"), "bar") },
   *     { camera: { look: "guard", over: "mira" }, says: [["mira", "Is it still locked?"], ["guard", "It is."]] },
   *   ],
   *   end: ({ world }) => { world.state.met = true },
   * })
   */
  export function cutscene(def: CutsceneDef): Cutscene
  export interface Cutscene { readonly cutscene: true }
  export interface CutsceneDef {
    place: PlaceName
    shots: readonly FilmShot[]
    /** After the last shot, also when it was skipped. */
    end?(e: Event): void
    /** Seconds that the camera takes back to the player when nothing is in between, 1 by default. 0 cuts. */
    back?: number
    /** Black bars at the top and the bottom. true by default. */
    bars?: boolean
  }
  export interface FilmShot {
    readonly camera: CameraPlace
    /** Where the camera is at the end of the shot. It moves there all the while. */
    readonly to?: CameraPlace
    /** Seconds in which the picture moves over from the shot before. Without it there is a cut. */
    readonly blend?: number
    /** How long it is. By default as long as it takes to read what is said, or 3. */
    readonly seconds?: number
    /** What is said, one line after the other. */
    readonly says?: Line | readonly Line[]
    /** What happens at its start: send people somewhere, make a sound, fade, change the light. */
    readonly do?: (e: Event) => void
    /** The shot goes on until this is true, for `within` seconds at most, 10 by default. */
    readonly until?: (e: Event) => boolean
    readonly within?: number
  }

  /**
   * A dialogue with someone, the default export of a file in dialogues/. `world.talk` begins it, such as in their `use` rule. The two turn to each
   * other, the camera cuts between them, and each game has a screen for it. ui/dialogue.tsx of a game takes the place of that and draws `world.dialogue`.
   * It begins with the first step. One without `next` and without choices ends it.
   * @example
   * export default dialogue({
   *   with: "anna",
   *   steps: {
   *     hello: {
   *       says: [["anna", "You're late."], ["player", "I know."]],
   *       choices: [
   *         { text: "The train stood still.", next: "train" },
   *         { text: "I brought flowers.", if: ({ player }) => player.has("flowers"), do: ({ world }) => { world.state.liked = true }, next: "smile" },
   *         { text: "Goodbye." },
   *       ],
   *     },
   *     train: { says: "It always does.", next: "hello" },
   *     smile: { says: "Then come in.", do: ({ world }) => world.thing("anna").act("nod") },
   *   },
   * })
   */
  export function dialogue<const S extends string>(def: DialogueDef<S>): Dialogue
  export interface Dialogue { readonly dialogue: true }
  export interface DialogueDef<S extends string> {
    /** Who the player talks to. */
    with: ThingName
    steps: Readonly<Record<S, Step<NoInfer<S>>>>
    /** Where it begins, the first one by default. */
    start?: NoInfer<S>
    end?(e: Event): void
    /** "stays" leaves the camera where it is. "cuts" by default. */
    camera?: "cuts" | "stays"
  }
  export interface Step<S extends string> {
    /** One line of whom the player talks to, or lines with who says them. The player goes on with the space key. */
    readonly says: string | Line | readonly Line[]
    readonly do?: (e: Event) => void
    /** What the player can say then. Those whose `if` is false do not show. */
    readonly choices?: readonly Choice<S>[]
    /** The next step when there are no choices. A function can choose it by the state. */
    readonly next?: S | ((e: Event) => S | null)
  }
  export interface Choice<S extends string> { readonly text: string; readonly if?: (e: Event) => boolean; readonly do?: (e: Event) => void; /** Without it the dialogue ends. */ readonly next?: S }

  // ---------------------------------------------------------------------------------------------------------------
  // Models

  /**
   * A model of your own, the default export of a file in assets/. Use simple shapes or a glTF or FBX file beside it. A place can put such a file
   * without this too, by the name of the file: `put("Old_Chair", ...)` for assets/Old Chair.glb. This is for another size, direction or `hinge`,
   * and for two files in different folders that have the same name.
   * @example
   * export default model({
   *   size: [0.9, 2.05, 0.05],
   *   hinge: "left",
   *   parts: [
   *     { box: [0.9, 2.05, 0.045], material: "oak" },
   *     { ball: 0.03, at: [-0.38, 1.0, -0.05], material: "brass" },
   *   ],
   * })
   */
  export function model(def: ModelDef): Model
  export interface Model { readonly size: Vec3 }
  /** Beside what is here a model can say how it is held, what it weighs and more: `ichor help ThingFacts`. */
  export interface ModelDef extends ThingFacts {
    /** Width, height and depth. Its front looks to -z, and the middle of its bottom is at [0, 0, 0]. A model from a file has the size of its file without this. */
    size?: Vec3
    /** A .glb, .gltf or .fbx file in assets/. It is scaled to `size`. */
    file?: string
    /** Degrees that the file is turned by, clockwise from above, so that its front looks to -z. */
    turn?: number
    /**
     * What of a file goes to the point where a place puts it with `at: [x, y, z]`: the "middle" of its bottom by default, or the origin of the "file". With
     * that several files that were made around one origin, such as the parts of a street, fit together at one point. For rules it is `at` the middle of its bottom all the same.
     */
    origin?: "middle" | "file"
    /** What the materials of the file are, where the file does not say it. */
    materials?: FileMaterials
    /** The clips in the file that `play` in a pose runs, all together, by their names, each 60 seconds long at most. `ichor add model` lists them. */
    clips?: readonly string[]
    /** Nodes in the file that nobody shall see, by their names, with all that is below them: shapes for physics, rougher versions, a floor of the shop window. */
    hidden?: readonly string[]
    /**
     * Room that they leave free, as in a shelf, is free for rays, hands and other things. A house, a tent or a car can be one
     * model: things, people and the start can be `at` points inside of it. What sticks out of `size` is only seen.
     */
    parts?: readonly Part[]
    /** "thin" for what lies there and stops nobody, such as a key. A kind can say another one. */
    body?: "thin"
    /** How it drives, where a kind says `drives: true`. */
    drives?: Drives
    /** How people climb it, where a kind says `climb: true`: a "ladder" from its front and its back, and a "rope" from all around. */
    climb?: "ladder" | "rope"
    /** Where `turn` of a pose turns it: the middle by default, or its left or right edge as seen from the front. */
    hinge?: "middle" | "left" | "right"
    /** Where things on it stand, in meters above its bottom. Its top by default. */
    top?: number
    /** `true` for a bottle, a drinking glass and other small round things of clear glass: the sun throws a pattern of light through it on what is around it. */
    vessel?: true
    /** Who made it and the license, for files from elsewhere. */
    credit?: string
    /** Other names of it, with commas between them, that `ichor make` finds it by. */
    words?: string
    /** Whether it only holds the place of something that is still to be made, as a gray box of `ichor make` does. The next model that `ichor make` finds or fetches under its name takes its place. */
    placeholder?: true
  }
  /**
   * What materials in a model file are, by their names in the file. A name that the file does not have is refused, with a list of those that it has.
   * @example
   * export default model({
   *   file: "Oak Tree.glb",
   *   materials: { Leaves: { is: "leaves", like: "grass" }, Bark: { is: "trunk", like: "wood" } },
   * })
   */
  export type FileMaterials = Readonly<Record<string, {
    /**
     * `leaves` have the holes of their picture, and light goes through them. `trunk` and `twigs` are what holds them. An `awning` is cloth on a frame.
     * Light goes through `glass`. A `pane` is the glass of a window or a door between a room and the open, and a `door` the leaf of such a door: in the room one
     * hears more of what is outside through them than through walls. A `wall` and all floors outside get traces of weather and use, and what has
     * `paint` on wood is 0.45 times as rough as its file says. A file whose pictures show all that already says `"finished": true` in the
     * `extras` of the material, and it stays as it is. Of those floors, cars drive on a `road`, people prefer a `sidewalk`, a `curb` is its
     * edge, and `ground` is any other. A `decal` is paint, dirt or a crack on another surface, and throws no shadow. `plain` is none of these.
     *
     * In the file of a scene, the wind moves what says so itself, in the `extras` of a node, which are custom properties in Blender:
     * `"wind": { "moves": "leans", "root": [0, 0, 0], "reach": 4 }` is a tree of 4 meters that stands on the point `root` of its node.
     * A node with a `curtain` below it has light behind it at night with `"lit": "dim"`, "some" or "bright".
     */
    readonly is?: "plain" | "leaves" | "trunk" | "twigs" | "wood" | "paint" | "wall" | "road" | "sidewalk" | "curb" | "ground" | "glass" | "pane" | "door" | "curtain" | "awning" | "decal"
    /** How it sounds. */
    readonly like?: "stone" | "plaster" | "brick" | "wood" | "glass" | "metal" | "fabric" | "ceramic" | "plastic" | "rubber" | "grass"
    /**
     * What it is woven or knitted of. Then `bolt` or `threads` says how its threads run, unless the file does. Files can say that light gets through a
     * material, by KHR_materials_diffuse_transmission. That is cloth with a fabric, or as a `curtain` or an `awning`, and without them it is as paper is.
     */
    readonly fabric?: Fabric
    /** How many meters of cloth 1 is in its texture coordinates, across and down. The warp runs up in the picture, or is turned clockwise from there by the degrees of a third number. */
    readonly bolt?: readonly [wide: number, high: number, turn?: number]
    /** For a mesh whose picture stretches: `flat` lays its pieces flat, and the warp runs up in the picture. With `hang` it runs up each piece as it stands, as in clothes. */
    readonly threads?: "flat" | "hang"
    /** Whether it is a single layer of its `fabric`, which light gets through, for curtains, flags and lampshades: see `thin` of `material`. */
    readonly thin?: boolean
    /** Pictures for it, as paths in assets/, for files that name none or others. */
    readonly pictures?: FilePictures
    /**
     * Which way green goes in its picture of directions. A glTF file has `up`, as OpenGL and Blender do. DirectX and Unreal have `down`. With a
     * `normal` in `pictures` this has to be there. Without one, "down" turns the green of the picture in the file around.
     */
    readonly normal?: "up" | "down"
    /** How much of it is there: all, what its picture has as more than half there, or as much as that says. It goes before what the file says, and what is not `is: "glass"` lets no light through then. */
    readonly alpha?: "opaque" | "mask" | "blend"
    /** What the light that it gives off is multiplied with: 1 by default. */
    readonly bright?: number
    /** `false` where the colors at the corners of its meshes stand for something else, such as how much wind moves them, and shall not show. */
    readonly vertex_colors?: false
  }>>
  /** Pictures for a material in a model file, by what they are for: PNG, JPEG, TGA, WebP, BMP, TIFF, PSD, EXR or DDS files in assets/. */
  export interface FilePictures {
    /** In place of the color of the file. */
    readonly color?: string
    /** Which way the surface faces. It needs `normal`. */
    readonly normal?: string
    /** Gray: white is rough and black is smooth. */
    readonly rough?: string
    /** Gray: white is metal. */
    readonly metal?: string
    /** Both of these in one, as glTF has them: rough in green and metal in blue. */
    readonly packed?: string
    /** The light that it gives off, in place of that of the file. */
    readonly glow?: string
    /** Gray: white is there and black is not. It needs `alpha`. */
    readonly opacity?: string
    /**
     * The single stones or bricks of a `wall` or the `ground`, so that each gets a shade of its own. It lies on the surface as the picture of directions
     * does. tools/stones.py of the engine makes it from numbers: the rows of the wall and their joints, or the outline of each stone.
     */
    readonly stones?: string
  }
  /**
   * A scene of your own to build places on, the default export of a file in assets/: a glTF file with a street, a yard or a whole house, and
   * names for the parts of it. Places name it as their `base`, by the name of the file. What it looks like is what is solid.
   * @example
   * export default base({
   *   file: "yard/yard.gltf",
   *   materials: { Bricks: { is: "wall", like: "brick" }, Gravel: { is: "ground", like: "stone" } },
   *   outside: "town",
   *   about: "A yard between two brick houses.",
   *   start: { at: "yard.south", facing: "north" },
   *   areas: { yard: { from: [-4, -12], to: [4, 6], floor: 0, spots: { gate: [0, 5] } } },
   * })
   */
  export function base(def: BaseDef): Base
  export interface Base { readonly base: true }
  export interface BaseDef {
    /** A .glb, .gltf or .fbx file in assets/. Use meters with y up and the ground near y = 0. */
    file: string
    /** What the materials of the file are, where the file does not say it. Each one needs `like`, by which people walk and sounds come back. */
    materials?: FileMaterials
    /** Nodes in the file that nobody shall see, by their names, with all that is below them. */
    hidden?: readonly string[]
    /** What one hears outside in it. The `outside` of a look goes before it. It is needed unless the file says it. */
    outside?: "town" | "country" | "forest" | "sea" | "none"
    /** What it is, in a sentence. */
    about: string
    start: { readonly at: string; readonly facing: Direction | string | number }
    /** Its parts with their names, as rectangles between two corners, x to the east and z to the south. */
    areas: Readonly<Record<string, BaseArea>>
    /** What new rooms can't cut through, by what people call it. */
    solid?: Readonly<Record<string, { readonly from: readonly [x: number, z: number]; readonly to: readonly [x: number, z: number] }>>
    /** Who made it and the license, for files from elsewhere. */
    credit?: string
  }
  export interface BaseArea {
    readonly from: readonly [x: number, z: number]
    readonly to: readonly [x: number, z: number]
    /** The height of its floor. */
    readonly floor: number
    /** Meters from the floor to the ceiling. Without it there is the sky. */
    readonly height?: number
    /** Its walls, for things that stand `against` them: how thick each is, and how far things stay away from it. */
    readonly walls?: { readonly [S in Direction]?: { readonly thick: number; readonly gap?: number } }
    /** Points beside middle, north, east, south and west, or in place of them. */
    readonly spots?: Readonly<Record<string, readonly [x: number, z: number]>>
  }
  /** A point of a flat line, in meters. */
  export type Vec2 = readonly [number, number]
  export interface MeshDef {
    readonly positions: readonly Vec3[]
    /** Counterclockwise triangles. Three zero-based vertex indices per triangle. */
    readonly indices: readonly number[]
    /** Per vertex. Omit to compute area-weighted normals. */
    readonly normals?: readonly Vec3[]
    readonly uvs?: readonly Vec2[]
    readonly material?: MaterialName | Color | Material
    /** A dynamic mesh must be the only part of its model. Keep vertices within its original bounds. */
    readonly dynamic?: boolean
  }
  /** Indexed triangles as a part of a model. Use world.render.updateMesh for dynamic vertices.
   * @example
   * model({ size: [2, 1, 1], parts: [mesh({ positions: [[-1,0,0],[1,0,0],[0,1,0]], indices: [0,1,2] })] })
   */
  export function mesh(def: MeshDef): Part
  /**
   * A part of a model. All edges are rounded a little, so that they catch the light. In lines of points, corners that turn by less than
   * 40 degrees become curves, and the others are edges.
   * @example
   * parts: [
   *   { box: [0.4, 0.03, 0.4], round: 0.01, at: [0, 0.45, 0], material: "oak" },
   *   { lathe: [[0.03, 0], [0.012, 0.02], [0.012, 0.4], [0.03, 0.45]], material: "brass" },
   *   { tube: [[-0.06, 0, 0], [-0.06, 0, -0.03], [0.06, 0, -0.03], [0.06, 0, 0]], radius: 0.005, at: [0, 0.3, -0.2], material: "steel" },
   *   { outline: [[-0.1, 0], [0.1, 0], [0.1, 0.2], [-0.1, 0.2]], holes: [[[-0.05, 0.05], [0.05, 0.05], [0, 0.15]]], depth: 0.01, material: "iron" },
   * ]
   */
  export type Part = (
    | { readonly geometry: MeshDef & { readonly normals: readonly Vec3[] } }
    /** Width, height and depth. With `swell` its sides are soft, as those of a cushion: the largest ones stick out by so many meters in the middle. */
    | { readonly box: Vec3; readonly round?: number; readonly swell?: number }
    /** Its radius, or the width, height and depth of an egg. */
    | { readonly ball: number | Vec3 }
    | { readonly cylinder: readonly [radius: number, height: number]; readonly round?: number }
    /**
     * An outline that is turned around y, for bottles, knobs, lampshades and legs: points with their distance from the middle and their
     * height, from the bottom up. For a hollow thing, go up on the outside and down on the inside, to [0, height]. `oval` is depth over width.
     * With `sides` it has so many flat ones, one of which looks to the front: 6 for a nut, 8 for a gem or a tower, 4 for a pyramid.
     */
    | { readonly lathe: readonly Vec2[]; readonly round?: number; readonly oval?: number; readonly sides?: number }
    /**
     * A bar along points, for handles, pipes, wires, straps and leaves. `radius` is one number or one for each point, `bend` the radius of
     * its corners, as wide as they can be by default. `flat` makes a band of it: 0.2 is five times as wide as it is thick. A band is wide
     * across the plane that it bends in. A bar that ends where it begins is closed.
     */
    | { readonly tube: readonly Vec3[]; readonly radius: number | readonly number[]; readonly bend?: number; readonly flat?: number }
    /** A ring that lies flat: the radius of its middle line, and that of the bar that it is made of. */
    | { readonly ring: readonly [radius: number, thick: number] }
    /**
     * A sheet that stands upright, for whatever is flat and no box: its corners as x and y, seen from the back, so that +x is on the left
     * from the front. `depth` is how thick it is, around z = 0. `corners` rounds its corners, and `round` the edges to the front and the back.
     */
    | { readonly outline: readonly Vec2[]; readonly depth: number; readonly holes?: readonly (readonly Vec2[])[]; readonly corners?: number; readonly round?: number }
    /** Letters that stick out a little. `height` is that of capitals. */
    | { readonly text: string; readonly height: number }
    /** Parts that are put and turned as one. */
    | { readonly parts: readonly Part[] }
  ) & {
    /** Where the middle of its bottom goes, or the origin of its points. */
    readonly at?: Vec3
    /** Degrees around y, clockwise from above, then x, which leans it back, and z. */
    readonly turn?: Vec3
    readonly material?: MaterialName | Color | Material
    /** Along which of its own sides the grain of a box or an outline out of wood or steel runs, before it is turned: "y" by default, which is up. A shelf has "x". */
    readonly grain?: "x" | "y" | "z"
    /** The flat side that its light leaves through, for a material with a `beam`, before it is turned. `left` is that of +x, as one sees it from the front. */
    readonly lens?: "front" | "back" | "left" | "right" | "top" | "bottom"
    /** The wheel that it is, or a part of: 0 for the first one of `drives.wheels`. */
    readonly wheel?: number
  }
  /**
   * Repeats parts: so many times, or once for each item of a list.
   * @example
   * parts: [
   *   { box: [0.4, 0.03, 0.4], at: [0, 0.45, 0], material: "oak" },
   *   each([-0.17, 0.17], x => each([-0.17, 0.17], z => ({ cylinder: [0.015, 0.45], at: [x, 0, z], material: "steel" }))),
   *   each(12, i => ({ parts: [{ box: [0.002, 0.01, 0.001], at: [0, 0.09, 0] }], turn: [0, 0, i * 30], at: [0, 0.6, 0] })),
   * ]
   */
  export function each(count: number, part: (i: number) => Part | readonly Part[]): Part
  export function each<const T>(list: readonly T[], part: (item: T, i: number) => Part | readonly Part[]): Part
  /**
   * A material of the game by a name of its own, the default export of a file in assets/. Models and rooms use it by the name of the file.
   * `ichor make` writes one for words such as "mossy stone floor".
   * @example
   * export default material({ of: "steel", color: "#24405c", rough: 0.6 })
   */
  export function material(def: MaterialDef): OwnMaterial
  export interface OwnMaterial { readonly like?: string }
  export interface MaterialDef {
    /** What it is but for the rest of what is said here. */
    of?: EngineMaterial
    /** In place of its own color, or the average color of `pictures`. */
    color?: Color
    /** From 0 for a mirror to 1 for chalk, or the average of `pictures`. */
    rough?: number
    metal?: boolean
    /** What it is woven or knitted of. Its threads run up and down, as they do in clothes. */
    fabric?: Fabric
    /**
     * Whether it is a single layer of its `fabric`, which light gets through, for curtains, flags and lampshades. A lamp behind red silk makes a room red, and
     * denim keeps nearly all of it back. The light is weaker behind two layers: a box or an outline has two, its front and its back, and a lathe has one when
     * its line of points only goes up, as for a lampshade. Without `thin`, cloth covers something and lets no light through.
     */
    thin?: boolean
    /** The light that it gives off, in lux on its own surface: 500 for the screen of a phone, 15000 for a frosted bulb, 300000 for the lens of a flashlight. */
    glow?: number
    /** Degrees that the light goes into, for a lamp that shines one way: 12 for a searchlight, 25 for a flashlight, 40 for a headlight, 60 for a lamp over a stage. It is as much light as without, so it is brighter there. The part says with `lens` out of which side it comes. */
    beam?: number
    /** Whether it has a grain, as wood has: its pictures run up and down along it, and `grain` of a part says which way that is there. Without it, as in `of`. */
    grain?: boolean
    /** A folder in assets/ with the pictures color, normal and shine, as jpg or png: its color, its relief, and how rough it is in green and whether it is metal in blue. */
    pictures?: string
    /** How many meters the pictures are wide. */
    wide?: number
    /** How well tires hold on it: 1 as on dry asphalt, which is the default, 0.7 on wet stones and 0.15 on ice. */
    grip?: number
    /** How it sounds. */
    like?: "stone" | "plaster" | "brick" | "wood" | "metal" | "fabric" | "ceramic" | "plastic" | "rubber" | "grass"
    /** Who made it and the license, for pictures from elsewhere. */
    credit?: string
    /** Other names of it, with commas between them, that `ichor make` finds it by. */
    words?: string
  }
  /** `opal` is the white glass around a lamp: with `glow` it is a little darker toward its rim, as frosted globes are. */
  export type EngineMaterial = "oak" | "walnut" | "pine" | "steel" | "brass" | "iron" | "paper" | "leather" | "plaster" | "brick" | "concrete" | "tiles" | "glass" | "rubber" | "cloth" | "plastic" | "paint" | "opal"
  /**
   * What cloth is made of. It says how it takes the light and which threads or stitches one sees up close: "cotton" is that of shirts and tablecloths, "twill" that
   * of chinos, "jersey" that of T-shirts, "rib" that of collars and cuffs, "knit" that of sweaters, "fleece" that of hoodies, "wool" that of coats, and "nylon"
   * that of rain jackets and padded ones. Its color is that of the material. For a model from a file, `materials` says it for each of
   * its materials. While the game runs, `ichor do material NAME fabric=wool` changes it and keeps it in `materials.json`.
   * @example
   * export default model({ size: [0.5, 0.15, 0.4], parts: [{ box: [0.5, 0.15, 0.4], swell: 0.02, material: { color: "#7a2f2a", fabric: "corduroy" } }] })
   * // assets/scarecrow.ts, for assets/scarecrow.glb with the materials Coat and Trousers
   * export default model({ size: [0.7, 1.8, 0.4], file: "scarecrow.glb", materials: { Coat: { fabric: "wool", threads: "hang" }, Trousers: { fabric: "denim", threads: "hang" } } })
   */
  export type Fabric = "cotton" | "twill" | "denim" | "jersey" | "rib" | "knit" | "fleece" | "wool" | "corduroy" | "nylon" | "satin" | "linen" | "leather" | "silk"
  /** The materials of the engine, and those of the game. */
  export type MaterialName = EngineMaterial | keyof Materials
  export interface Material { readonly color?: Color; readonly of?: MaterialName; /** From 0 for a mirror to 1 for chalk. */ readonly rough?: number; readonly metal?: boolean; readonly fabric?: Fabric; /** Whether it is a single layer of its fabric, which light gets through. */ readonly thin?: boolean; /** The light that it gives off, in lux on its own surface: 500 for the screen of a phone, 15000 for a frosted bulb, 300000 for the lens of a flashlight. */ readonly glow?: number; /** Degrees that the light goes into, for a lamp that shines one way: 25 for a flashlight. `ichor help beam` has one. */ readonly beam?: number }

  // ---------------------------------------------------------------------------------------------------------------
  // Screens

  /** State passed to a skin. The path starts with the screen name. Use children to keep a button label or the contents of a slot. */
  export interface WidgetState {
    readonly tag: keyof JSX.IntrinsicElements
    readonly path: string
    readonly name: string | null
    readonly style: JSX.Style
    readonly children: JSX.Child
    readonly focused: boolean
    readonly disabled: boolean
    readonly hovered: boolean
    /** Short activation pulse, including keyboard and controller activation. */
    readonly pressed: boolean
    readonly grabbed: boolean
    readonly lifted: boolean
  }
  export interface SliderState extends WidgetState {
    readonly value: number
    readonly from: number
    readonly to: number
    readonly step: number
    readonly fraction: number
  }
  export interface ChoiceState extends WidgetState {
    readonly value: string
    readonly of: readonly string[]
    readonly index: number
    readonly label: string
    readonly labels: readonly string[]
  }
  export interface InputState extends WidgetState {
    readonly value: string
    readonly hint: string
    readonly most: number
    /** Character index, counting a Unicode code point once. */
    readonly caret: number
    readonly before: string
    readonly after: string
  }
  /** Pointer position in the control's content area, after undoing transforms. u and v are fractions from left and top, and may go outside 0..1 while dragging. */
  export interface ControlPoint {
    readonly x: number
    readonly y: number
    readonly width: number
    readonly height: number
    readonly u: number
    readonly v: number
  }
  export type ControlDirection = "left" | "right" | "up" | "down"
  export interface PointerEvent extends ControlPoint {
    readonly phase: "down" | "move" | "up"
    readonly captured: boolean
    readonly inside: boolean
  }
  export interface ScrollState {
    readonly path: string
    readonly width: number
    readonly height: number
    readonly offset: number
    readonly extent: number
    /** Scroll position from 0 to 1 and fraction of the list visible. */
    readonly fraction: number
    readonly visible: number
  }
  export interface CursorState {
    /** The cursor is drawn at this point. Offset its children to place the hotspot. */
    readonly x: number
    readonly y: number
    readonly width: number
    readonly height: number
    readonly time: number
    readonly interactive: boolean
    readonly holding: boolean
    readonly dragging: boolean
    readonly control: string | null
  }
  export interface TooltipState {
    readonly text: string
    readonly path: string
    readonly x: number
    readonly y: number
    readonly width: number
    readonly height: number
    readonly screenWidth: number
    readonly screenHeight: number
  }
  /**
   * Put a Theme in shared/theme.tsx and pass it as theme in game.ts. Each skin draws the inside of a control
   * with ordinary JSX, including images, animation and effects. Size it with style or its children. Skinned controls
   * start with no built-in decoration and establish a relative position. Keep interactive elements outside the skin.
   * A control's own skin wins. Use skin={false} to restore the built-in look on one control.
   * @example
   * import type { Theme } from "ichor"
   * export const theme: Theme = {
   *   slider: ({ fraction, focused }) => (
   *     <box style={{ position: "relative", width: "100%", height: 28, justifyContent: "center" }}>
   *       <box style={{ height: 6, backgroundColor: "#233040" }}>
   *         <box style={{ width: `${fraction * 100}%`, height: 6, backgroundColor: "#ffd560" }} />
   *       </box>
   *       <image src="dial.png" style={{ position: "absolute", left: `${fraction * 100}%`, top: 0, margin: [0, -14], width: 28, opacity: focused ? 1 : 0.7 }} />
   *     </box>
   *   ),
   *   cursor: ({ interactive }) => <image src={interactive ? "hand.png" : "pointer.png"} style={{ width: 32 }} />,
   * }
   */
  export interface Theme {
    /** Override styles by tag, path, name or interaction state, including on engine screens. */
    readonly style?: (state: WidgetState) => JSX.Loose<JSX.Style> | undefined
    /** Wrap, replace or hide a screen or overlay. Return root for screens to keep, null to hide one. */
    readonly screen?: (screen: { readonly name: string; readonly layer: number; readonly root: JSX.Element }) => JSX.Element | null
    readonly button?: (state: WidgetState) => JSX.Child
    readonly control?: (state: WidgetState) => JSX.Child
    readonly slider?: (state: SliderState) => JSX.Child
    /** Map a click or drag to a fraction. For a vertical slider use ({ v }) => 1 - v. */
    readonly sliderAt?: (point: ControlPoint & SliderState) => number
    readonly switch?: (state: WidgetState & { readonly on: boolean }) => JSX.Child
    readonly choice?: (state: ChoiceState) => JSX.Child
    /** Map a click to the index of an option. Return null or an out-of-range index to ignore it. */
    readonly choiceAt?: (point: ControlPoint & ChoiceState) => number | null
    readonly tab?: (state: ChoiceState & { readonly selected: boolean }) => JSX.Child
    readonly input?: (state: InputState) => JSX.Child
    readonly slot?: (state: WidgetState & { readonly id: string; readonly filled: boolean }) => JSX.Child
    /** A slot's floating preview, drawn from the pointer or the center of the focused slot. false hides it. */
    readonly dragPreview?: false | ((state: { readonly id: string; readonly children: JSX.Child; readonly width: number; readonly height: number }) => JSX.Child)
    readonly bar?: (state: WidgetState & { readonly value: number }) => JSX.Child
    /** Show or suppress the built-in focus ring. A skin can draw its own using focused. */
    readonly focusRing?: boolean
    /** Drawn over the list in its own coordinates. */
    readonly scrollbar?: false | ((state: ScrollState) => JSX.Child)
    /** Drawn in screen coordinates. */
    readonly tooltip?: false | ((state: TooltipState) => JSX.Child)
    readonly cursor?: false | ((state: CursorState) => JSX.Child)
  }

  /**
   * Native animation for JSX. Import from "ichor". Every tag accepts these props, with or without the motion prefix.
   * A key identifies a child across updates. Exit plays automatically while the parent stays, or on the root of a screen.
   * Targets can also name entries in variants. Labels pass down to descendants. See MotionProps, Transition and Style.
   * @example
   * // ui/pause.tsx
   * import { motion, screen, stagger } from "ichor"
   * export default screen({
   *   modal: true,
   *   view: ({ world }) => (
   *     <motion.box initial="out" animate="in" exit={{ x: -500 }}
   *       transition={{ delayChildren: stagger(0.05) }} style={{ gap: 12 }}>
   *       {["Play", "Settings"].map(label => (
   *         <motion.button key={label} first={label === "Play"}
   *           variants={{ out: { x: -400, opacity: 0 }, in: { x: 0, opacity: 1 } }}
   *           transition={{ type: "spring", stiffness: 300, damping: 24 }}
   *           whileFocus={{ x: 38, rotate: -4, scale: 1.08 }}
   *           style={{ width: 320, height: 80, backgroundColor: "#c30b42", fontSize: 48 }}
   *           press={() => label === "Play" ? world.closeScreen() : world.openScreen("options")}>
   *           <text>{label}</text>
   *         </motion.button>
   *       ))}
   *     </motion.box>
   *   ),
   * })
   */
  export const motion: { readonly [K in keyof JSX.IntrinsicElements]: (props: JSX.IntrinsicElements[K]) => JSX.Element }
  /** Delay successive children in seconds. Use in transition.delayChildren or transition.delay. */
  export function stagger(seconds: number, options?: { readonly from?: "first" | "last" | "center" | number; readonly startDelay?: number }): JSX.Stagger
  export type Variants = Readonly<Record<string, JSX.MotionTarget>>
  export type Transition = JSX.Transition


  /**
   * Something on the screen, the default export of a file in ui/. Use ichor help motion for animated screens.
   * @example
   * export default screen({
   *   show: ({ world }) => world.stage === "play",
   *   view: ({ player }) => (
   *     <box style={{ position: "absolute", left: 32, bottom: 32, gap: 8 }}>
   *       {player.items.map(i => <text>{i.name}</text>)}
   *     </box>
   *   ),
   * })
   * // <mark over="guard">...</mark> follows something in the world: `ichor help mark`.
   */
  export function screen(def: ScreenDef): Screen
  export interface Screen { readonly screen: true }
  export interface ScreenDef {
    show?: (e: Event) => boolean
    /**
     * Reuse the previous view and its handlers while these values stay equal.
     * Include every game value used to build them. Return null for a live view.
     * Animations, pointer input and focus continue independently.
     * @example
     * viewKey: ({ world }) => [world.state.score, world.state.message]
     */
    viewKey?: (e: Event) => readonly (string | number | boolean | null)[] | null
    view: (e: Event) => JSX.Element
    /** Only visible through world.openScreen(name). It pauses play and hides other game screens. */
    modal?: boolean
    open?: (e: Event) => void
    close?: (e: Event) => void
    /** Left or right bumper on an open modal screen. */
    page?: (e: Event & { readonly by: -1 | 1 }) => void
    /** Handle Escape or controller Back while this screen is visible. The frontmost handler wins. */
    back?: (e: Event) => void
    /** Whether the world stands still while it shows, and the mouse is free. */
    pauses?: boolean
    /** Those with a higher one are in front. */
    layer?: number
    /**
     * What this screen shows in place of the engine, which else shows it by itself: what the use key does, what the player was told, and
     * what people say. A screen that reads `world.prompt`, `world.message` or `world.lines` says it here: `shows: ["prompt", "message"]`,
     * or `shows: []` when it only looks at them.
     */
    shows?: readonly ("prompt" | "message" | "lines")[]
    /** Whether it also shows in cutscenes. false by default. ui/captions.tsx takes the place of the lines that each game shows there. */
    cutscenes?: boolean
  }

  // ---------------------------------------------------------------------------------------------------------------
  // Tests

  /**
   * A test, the default export of a file in tests/. A bot plays through the controls that a player has, without drawing. A test is
   * about one place: when a rule goes on to another one, the bot does nothing more.
   * @example
   * export default test({
   *   place: "hall",
   *   play({ bot, world, expect }) {
   *     bot.take("office_key")
   *     bot.use("office_door")
   *     expect(world.thing("office_door").open, "the key opens the office")
   *     bot.goTo("office")
   *   },
   * })
   */
  export function test(def: TestDef): Test
  export interface Test { readonly test: true }
  export interface TestDef {
    place: PlaceName
    /** Seconds that it may take in the game. 600 by default. */
    within?: number
    /** Seconds that the computer may work on it, up to 120. 20 by default, which is about ten minutes in the game. */
    timeout?: number
    play(e: Event & { readonly bot: Bot; expect(fact: boolean, why: string): void }): void
    /** Has to be true in every tick. */
    always?: (e: Event) => boolean
  }
  /** What code for `ichor run` gets. It runs at the first moment of a place, and nothing that it changes stays. */
  export interface Trial extends Event { readonly bot: Bot; readonly level: Level }
  /** Questions about a place as it is now. A spot, an area or a thing can stand for where it is. */
  export interface Level {
    at(what: Somewhere): Vec3
    /** The smallest area around it. */
    areaOf(what: Somewhere): AreaName | null
    isIn(what: Somewhere, area: AreaName): boolean
    /** At 1.6 meters a second by default. Null when there is no way. */
    secondsToWalk(from: Somewhere, to: Somewhere, speed?: number): number | null
    /** Whether someone gets from one to where the other is in reach, with the doors as they are now: a shut one is in the way. */
    canReach(from: Somewhere, to: Somewhere): boolean
    /** Whether something is before the eyes of a character, or of the player if they stood there. It does not count light. */
    canSee(from: Somewhere, to: Somewhere): boolean
    /** Where one more thing would go, for a kind or for a size, or why it does not fit. */
    fits(what: KindName | Vec3, where: Where): { readonly at: Vec3; readonly area: AreaName | null } | { readonly why: string; readonly valid?: readonly string[]; readonly example?: string }
  }
  export type Somewhere = Spot | ThingName | "player" | Vec3
  export interface Bot {
    /** Walks there as a player would. The test fails when there is no way. */
    goTo(where: Spot | ThingName | Vec3, how?: { readonly run?: boolean; readonly sneak?: boolean; /** Meters from the middle of it, up to which it goes. By default it stands in front of a thing, and 1 meter from a character. */ readonly near?: number }): void
    lookAt(what: Body | Spot | ThingName | Vec3): void
    /** Goes to a thing or a character and presses the use key at it. */
    use(what: ThingName): void
    /** Drives what the player is in to a place, or through some after each other, and stops there. `use` gets in, and `goTo` and `leave` get out: `bot.use("car"); bot.drive("street.end")`. */
    drive(where: Spot | ThingName | Vec3 | readonly (Spot | ThingName | Vec3)[], how?: { /** Meters a second at most, 9 by default. */ readonly speed?: number; /** Meters from the last place that are near enough, 2.5 by default. */ readonly near?: number }): void
    leave(): void
    /** Climbs something from the end where the player is to the other one. `goTo` takes ladders by itself. */
    climb(what: ThingName): void
    /** `use` for something that can be carried, and checks that the player has it then. */
    take(what: ThingName): void
    /** Throws what is in the player's hands. */
    throwAt(what: Spot | ThingName | Vec3): void
    /** Holds a key or a button of a gamepad down, 0.1 seconds by default. With `pull` a trigger is down in part, such as 0.5. With `at` it turns to something first and keeps it in the middle of the picture meanwhile: `bot.press("click", 0.1, { at: "drone_1" })`. */
    press(key: Key | Button | "escape" | "pad_menu", seconds?: number, how?: { readonly at?: Body | Spot | ThingName | Vec3; readonly pull?: number }): void
    /** Holds a stick of a gamepad to one side for some seconds, 0.5 by default. The first number is to the right and the second one up, from -1 to 1: `bot.stick("left", [0, 1], 2)` walks ahead, and `bot.stick("right", [0.5, 0])` looks to the right. */
    stick(which: "left" | "right", to: readonly [number, number], seconds?: number): void
    /** Holds one of the game's own keys or a button of a gamepad down while the test goes on, until `hold(key, false)`. */
    hold(key: Key | Button, on?: boolean): void
    /** Presses a button of a screen, by its text. */
    click(button: string): void
    /** Points at something with the mouse and clicks on it, in a view with a pointer. */
    clickOn(what: Spot | ThingName | Vec3): void
    /** Turns the wheel of the mouse. The camera comes nearer below 0 and goes away above it. */
    turnWheel(by: number): void
    /** Waits until the player stands where a click sent them. */
    arrive(): void
    /** Chooses what the player says in a dialogue, by its text. Lines before that go by. */
    choose(text: string): void
    /** Lets the cutscene that runs go on to its end. All other functions of a bot skip it. */
    watch(): void
    /** Gives a slider, a switch, a choice, tabs or an input another value, by the `name` of the element. */
    set(name: string, value: number | boolean | string): void
    /** Drags what is in one slot to another one, by their `id`. */
    drag(from: string, to: string): void
    /** Whether the screens show a text now, such as `expect(bot.reads("Your time"), "the time shows at the end")`. */
    reads(text: string): boolean
    sneak(on: boolean): void
    wait(seconds: number): void
    /** What happened so far, a line each with its second: who saw or heard whom, what rules changed, where the player went. A test that fails tells the last ones. */
    happened(): readonly string[]
    /** Waits until something is true. The test fails when it takes longer than `within`, 30 seconds by default. */
    waitUntil(fact: (e: Event) => boolean, why: string, within?: number): void
  }
}

/** Optional game code built entirely on the public API. */
declare module "ichor/standard" {
  import type { Display, Screen, World } from "ichor"
  /** Pass display and start to game() to opt into restoring these controls. Call save() to persist changes. */
  export const standardSettings: {
    display(): Display
    start(): void
    save(display?: Display): void
    reset(): void
  }
  /** Named checkpoints in storage. The default slot is "auto". Loading without a slot uses the newest checkpoint. */
  export const standardSaves: {
    save(world: World, slot?: string): void
    load(world: World, slot?: string): void
    list(): Save[]
    remove(slot: string): void
  }
  export interface Save {
    readonly slot: string
    readonly place: string
    readonly time: number
    readonly when: string
    readonly picture: string | null
  }
  /**
   * A modal screen. Export it from any ui/ file and open it by that file's name.
   * @example
   * // ui/pause.tsx
   * import { pauseMenu } from "ichor/standard"
   * export default pauseMenu()
   * // game.ts
   * import { game } from "ichor"
   * import { standardSettings } from "ichor/standard"
   * export default game({ title: "Home", first: "home", display: standardSettings.display,
   *   start: standardSettings.start, back: ({ world }) => world.openScreen("pause") })
   */
  export function pauseMenu(options?: { saves?: boolean; settings?: boolean; restart?: boolean; quit?: boolean }): Screen
}

declare module "ichor/jsx-runtime" {
  export function jsx(tag: unknown, props: unknown, key?: string): JSX.Element
  export function jsxs(tag: unknown, props: unknown, key?: string): JSX.Element
  export const Fragment: unique symbol
}

declare namespace JSX {
  interface Element { readonly tag: string }
  interface ElementChildrenAttribute { children: {} }
  /** What every tag and every component can take. `key` tells which element of a list is which, for `transition`, `enter` and `leave`. */
  interface IntrinsicAttributes { readonly key?: string | number | undefined }
  type Child = Element | string | number | boolean | null | undefined | readonly Child[]
  type Size = number | `${number}%`
  /** All sides, [top and bottom, left and right], or [top, right, bottom, left]. */
  type Sides = number | readonly [number, number] | readonly [number, number, number, number]
  /**
   * CSS with the names of React. Lengths use a screen 1080 high by default. game.uiScale sets a custom scale. Sizes have the padding and
   * the border in them. What comes later is in front.
   */
  interface Style {
    /** Transforms affect the whole subtree after layout. Angles are clockwise degrees. Origins are fractions, 0.5 by default. */
    readonly x?: number
    readonly y?: number
    readonly scale?: number
    readonly scaleX?: number
    readonly scaleY?: number
    readonly rotate?: number
    readonly skewX?: number
    readonly skewY?: number
    readonly originX?: number
    readonly originY?: number
    /** Fractions of the box. For a wipe animate between two polygons with the same number of points. */
    readonly clipPath?: Polygon
    /** The alpha of a PNG in assets/ clips the subtree. */
    readonly maskImage?: string
    /** Fill or lettering, from left to right at zero degrees. */
    readonly gradient?: readonly [import("ichor").Color, import("ichor").Color, number?]
    readonly textStrokeWidth?: number
    readonly textStrokeColor?: import("ichor").Color
    readonly textShadow?: { readonly x: number; readonly y: number; readonly color: import("ichor").Color }
    /** Animate characterProgress from 0 to 1. Each glyph moves from this pose. stagger is the fraction spent starting successive glyphs. */
    readonly characters?: { readonly x?: number; readonly y?: number; readonly rotate?: number; readonly scale?: number; readonly opacity?: number; readonly stagger?: number }
    readonly characterProgress?: number
    readonly mixBlendMode?: "normal" | "plus-lighter" | "multiply" | "screen"
    /** Local blur radius, halftone cell size and horizontal ripple amplitude in layout pixels. */
    readonly blur?: number
    readonly halftone?: number
    readonly distortion?: number
    /** Phase in radians for distortion and custom shader instructions. */
    readonly shaderPhase?: number
    readonly shader?: UIShader
    readonly display?: "flex" | "none"
    readonly flexDirection?: "row" | "column"
    readonly flexWrap?: "nowrap" | "wrap"
    readonly justifyContent?: "flex-start" | "center" | "flex-end" | "space-between" | "space-around" | "space-evenly"
    readonly alignItems?: "stretch" | "flex-start" | "center" | "flex-end"
    readonly alignSelf?: "stretch" | "flex-start" | "center" | "flex-end"
    readonly flex?: number
    readonly flexGrow?: number
    readonly flexShrink?: number
    readonly gap?: number
    /** "absolute" goes by the nearest box around it that has a `position`, or else by the screen. */
    readonly position?: "relative" | "absolute"
    readonly left?: Size
    readonly right?: Size
    readonly top?: Size
    readonly bottom?: Size
    readonly width?: Size
    readonly height?: Size
    readonly minWidth?: Size
    readonly minHeight?: Size
    readonly maxWidth?: Size
    readonly maxHeight?: Size
    readonly padding?: Sides
    readonly margin?: Sides
    readonly backgroundColor?: import("ichor").Color
    readonly borderColor?: import("ichor").Color
    readonly borderWidth?: number
    readonly borderRadius?: number
    readonly opacity?: number
    /** White by default. This and the rest goes on to what is inside. */
    readonly color?: import("ichor").Color
    /** 20 by default. */
    readonly fontSize?: number
    readonly fontWeight?: "normal" | "bold"
    /** Or the name of a font that the game has in assets/fonts. `uv run tools/fonts.py GAME NAME FONT` in the engine's folder makes one. */
    readonly fontFamily?: "sans" | "serif" | "mono" | (string & {})
    readonly letterSpacing?: number
    /** In sizes of the text. */
    readonly lineHeight?: number
    readonly textAlign?: "left" | "center" | "right"
    /** Seconds that a change of numbers and colors in this style takes, and of the value of a bar. */
    readonly transition?: number
    /** The style that it comes from when it appears, such as { opacity: 0, top: 20 }. That takes `transition` seconds, or 0.2. */
    readonly enter?: Loose<Style>
    /** The style that it goes to when it is gone, for an element whose parent stays and for the outermost one of a screen. */
    readonly leave?: Loose<Style>
  }
  /** Undefined counts as not there, so `color: hurt ? "#ff0000" : undefined` is fine. */
  type Loose<T> = { readonly [K in keyof T]?: T[K] | undefined }
  /**
   * Follows something in the world: a name or a line over someone's head, a health bar, a marker over the next goal. What is in it
   * stands on the point above the thing, and moves with the picture in each frame. It is as large at every distance, and behind the
   * rest of its screen. `bot.reads` and `ichor do screens` count it only while it shows.
   * @example
   * view: ({ world, player }) => <>
   *   {world.all("neighbor").filter(n => player.distance(n) < 12).map(n => (
   *     <mark key={n.name} over={n} behind_walls="hide"><text>{n.label}</text><bar value={n.health / 100} /></mark>
   *   ))}
   *   <mark over="front_door" up={0.4} out_of_view="edge" style={{ alignItems: "center", color: "#ffd24a" }}>
   *     <text>Way out</text>
   *     <arrow />
   *   </mark>
   * </>
   */
  interface Mark extends Shared {
    /** A thing or someone, whose top it stands on, or a spot or a point. Something that is carried has it over whoever carries it, and what is gone has none. */
    readonly over: import("ichor").Body | import("ichor").ThingName | "player" | import("ichor").Spot | import("ichor").Vec3
    /** Meters above that. 0.1 by default. A spot is on the floor, so it takes about 2 to be over a door. */
    readonly up?: number | undefined
    /** "edge" keeps it at the edge of the picture while what it is over is beside or behind the camera. "hide" by default. */
    readonly out_of_view?: "hide" | "edge" | undefined
    /** Whether it hides while a wall or a thing is before the point that it stands on. "show" by default. */
    readonly behind_walls?: "show" | "hide" | undefined
    /** Boxes, texts, images, bars and arrows. */
    readonly children?: Child
  }
  type Polygon = readonly (readonly [number, number])[]
  type Register = "r" | "g" | "b" | "a" | "u" | "v" | "phase" | "temp"
  /** A custom pixel program of up to 16 instructions. Registers start with straight RGBA, local UV, shaderPhase and zero.
   * Each instruction writes op(left, right) to its destination. sin uses only the left operand, step is left >= right.
   * @example
   * <box style={{ width: 400, height: 220, backgroundColor: "#ff1745",
   *   shader: [["mul", "temp", "v", 90], ["add", "temp", "temp", "phase"], ["sin", "g", "temp", 0]]
   * }} animate={{ shaderPhase: [0, 6.283185] }} transition={{ ease: "linear", repeat: Infinity }} />
   */
  type UIShader = readonly (readonly ["add" | "sub" | "mul" | "min" | "max" | "sin" | "step" | "fract", Register, Register | number, Register | number])[]
  interface Stagger { readonly step: number; readonly from: "first" | "last" | "center" | number; readonly startDelay: number }
  type Easing = "linear" | "easeIn" | "easeOut" | "easeInOut" | "backIn" | "backOut" | "circIn" | "circOut" | readonly [number, number, number, number]
  /** Durations and delays are in seconds. Springs use stiffness, damping and mass, or an explicit duration to set their end. */
  interface Timing {
    readonly type?: "tween" | "spring"
    readonly duration?: number
    readonly delay?: number | Stagger
    readonly ease?: Easing
    /** One normalized time per keyframe, starting at 0 and ending at 1. */
    readonly times?: readonly number[]
    /** Additional plays, or Infinity. */
    readonly repeat?: number
    readonly repeatDelay?: number
    readonly repeatType?: "loop" | "reverse" | "mirror"
    readonly stiffness?: number
    readonly damping?: number
    readonly mass?: number
    readonly velocity?: number
  }
  type Animated = Exclude<keyof Style, "transition" | "enter" | "leave" | "margin" | "padding" | "shader" | "gradient" | "characters" | "textShadow">
  type Transition = Timing & { readonly delayChildren?: number | Stagger; readonly staggerChildren?: number; readonly default?: Timing } & Partial<Record<Animated, Timing>>
  type MotionTarget = { readonly [K in Animated]?: Style[K] | readonly (Style[K] | null)[] } & { readonly transition?: Transition }
  /** Arrays are keyframes. null starts from the current value. A new target takes over from the current pose. */
  interface MotionProps {
    readonly initial?: MotionTarget | string | false
    readonly animate?: MotionTarget | string
    readonly exit?: MotionTarget | string
    readonly variants?: import("ichor").Variants
    readonly transition?: Transition
    /** Mouse, keyboard or controller selection. */
    readonly whileFocus?: MotionTarget | string
    readonly whileHover?: MotionTarget | string
    /** A short pulse when a button is activated with mouse, keys or controller. */
    readonly whileTap?: MotionTarget | string
  }
  interface Shared extends MotionProps {
    readonly style?: Loose<Style> | undefined
    readonly key?: string | number | undefined
    /** What `try` calls it, and tests. */
    readonly name?: string | undefined
    /** A line that shows while the mouse or the focus is on it. */
    readonly tip?: string | undefined
    /** With "none", clicks and hover pass through the element and its children. */
    readonly pointerEvents?: "auto" | "none"
  }
  interface Skinned<K extends keyof import("ichor").Theme> extends Shared {
    readonly skin?: import("ichor").Theme[K] | false
    readonly focusRing?: boolean
    /** Keep the artwork and omit the control from focus and input. */
    readonly disabled?: boolean
    /** Optional custom hit region inside the layout box, in local coordinates. */
    readonly hitTest?: (point: import("ichor").ControlPoint) => boolean
    readonly focused?: Loose<Style> | undefined
    readonly first?: boolean | undefined
  }
  /**
   * A focusable region with game-defined drawing and input. Give it a size or children. A pointer down captures
   * moves and the release even outside the region. Without onPointer a click activates onAction("enter").
   * Keyboard and controller directions move focus unless listed in directions. Tab still moves focus.
   * @example
   * <control name="custom" style={{ width: 240, height: 90 }}
   *   onPointer={({ phase, captured, u }) => {
   *     if (phase === "down" || captured) world.state.value = Math.max(0, Math.min(1, u))
   *   }}
   *   directions={["left", "right"]}
   *   onAction={key => { world.state.value = key === "left" ? 0 : key === "right" ? 1 : 0.5 }}
   *   skin={({ focused }) => <text style={{ fontSize: focused ? 34 : 28 }}>{world.state.value}</text>}
   * />
   */
  interface Control extends Skinned<"control"> {
    readonly children?: Child
    readonly onPointer?: (event: import("ichor").PointerEvent) => void
    readonly onAction?: (action: import("ichor").ControlDirection | "enter") => void
    readonly directions?: readonly import("ichor").ControlDirection[]
    readonly onWheel?: (event: import("ichor").ControlPoint & { readonly delta: number }) => void
  }
  interface IntrinsicElements {
    /** Custom visuals, hit testing, gestures and keyboard/controller actions. */
    control: Control
    /** Holds others, in a column unless the style says otherwise. */
    box: Shared & { readonly children?: Child }
    /** Breaks into lines where it is too long, and at "\n". A text in a text can have a style of its own. */
    text: Shared & { readonly children?: Child; /** For what people say: its size follows the player's setting for that. */ readonly subtitles?: boolean | undefined }
    /** A PNG file in assets/. It keeps its shape when the style has one size. */
    image: Shared & { readonly src: string; /** Only a part of it, in its own pixels: [left, top, width, height]. */ readonly cut?: readonly [number, number, number, number] | undefined; /** A color that it is multiplied with, so that a white picture gets that color. */ readonly tint?: import("ichor").Color | undefined }
    /** Can be pressed with the mouse, the enter key and a gamepad. What is inside is in its middle. There is a ring around the one that the keys are at. */
    button: Skinned<"button"> & { readonly press: () => void; readonly children?: Child }
    /** Children in a column that scrolls when they are too long. */
    list: Shared & { readonly children?: Child; readonly scrollbar?: import("ichor").Theme["scrollbar"] }
    /** A bar that is filled from 0 to 1, 160 by 8 without a size. `color` of the style fills it. */
    bar: Shared & { readonly value: number; readonly skin?: import("ichor").Theme["bar"] | false }
    /** Follows something in the world. `ichor help mark` tells how. */
    mark: Mark
    /** In a mark, an arrow to what that is over: down while it is in view, and outwards at the edge of the picture. 24 by 24 without a size, in the `color` of the style. */
    arrow: Shared
    /** A knob on a line, to pull with the mouse or to move with the keys. From 0 to 1 in 20 steps by default. 240 by 32 without a size, in the `color` of the style. */
    slider: Skinned<"slider"> & { readonly value: number; readonly set: (value: number) => void; readonly from?: number | undefined; readonly to?: number | undefined; readonly step?: number | undefined; readonly fractionAt?: import("ichor").Theme["sliderAt"] | false }
    /** Something that is on or off. */
    switch: Skinned<"switch"> & { readonly on: boolean; readonly set: (on: boolean) => void }
    /** One of some values, which the arrows beside it and the keys go through from the first to the last. Dots below it show which one it is, for up to 12 values. `say` gives the text for each, by default its name with spaces. */
    choice: Skinned<"choice"> & { readonly value: string; readonly of: readonly string[]; readonly set: (value: string) => void; readonly say?: ((value: string) => string) | undefined; readonly indexAt?: import("ichor").Theme["choiceAt"] | false }
    /** The same with all of them side by side, for the pages of a screen. */
    tabs: Skinned<"tab"> & { readonly value: string; readonly of: readonly string[]; readonly set: (value: string) => void; readonly say?: ((value: string) => string) | undefined }
    /** A line of text that the player types. It takes `most` letters, 60 by default, and shows `hint` while it is empty. */
    input: Skinned<"input"> & { readonly value: string; readonly set: (text: string) => void; readonly most?: number | undefined; readonly hint?: string | undefined }
    /** Its children in rows of so many. `gap` of the style is between all of them. */
    grid: Shared & { readonly columns: number; readonly children?: Child }
    /** A place for one thing, 72 by 72 without a size. `ichor help slot` tells how things go from one to another. */
    slot: Slot
  }
  /**
   * A place for one thing in an inventory. What is in it can be dragged to another slot with the mouse, or picked up and put down with the enter key.
   * Then `drop` of the slot that it comes to runs with the `id` of the one that it came from. The rule changes the state, and nothing moves by itself.
   * @example
   * // state: { bag: ["key", "", "", ""] } in game.ts
   * <grid columns={4} style={{ gap: 8 }}>
   *   {world.state.bag.map((item, i) => (
   *     <slot key={i} id={String(i)} tip={item === "" ? undefined : item} drop={from => {
   *       const bag = [...world.state.bag], k = Number(from)
   *       bag[i] = world.state.bag[k] ?? ""
   *       bag[k] = item
   *       world.state.bag = bag
   *     }}>
   *       {item !== "" && <image src={`${item}.png`} style={{ width: 56 }} />}
   *     </slot>
   *   ))}
   * </grid>
   */
  interface Slot extends Skinned<"slot"> {
    readonly id: string
    readonly drop: (from: string) => void
    /** When it is pressed without being dragged. */
    readonly press?: (() => void) | undefined
    readonly children?: Child
  }
}
