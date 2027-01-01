/** Shared byte layout with pkg/multiplayer/bits.blood. Use arithmetic for
 * the whole value. JavaScript bitwise operators retain only 32 bits. */
import type { BitReader, BitWriter } from "ichor"

function cycle(bits: number): number {
  if (!Number.isInteger(bits) || bits < 1 || bits > 53) throw new RangeError("integer width must be 1 through 53 bits")
  return 2 ** bits
}

function levels(low: number, high: number, bits: number): number {
  if (!Number.isInteger(bits) || bits < 1 || bits > 32) throw new RangeError("quantized width must be 1 through 32 bits")
  if (!Number.isFinite(low) || !Number.isFinite(high) || !(low < high) || !Number.isFinite(high - low)) {
    throw new RangeError("quantization needs an increasing range of finite width")
  }
  return 2 ** bits - 1
}

export function bitWriter(maxBytes = 16777216): BitWriter {
  if (!Number.isSafeInteger(maxBytes) || maxBytes < 0) throw new RangeError("invalid bit writer capacity")
  let data = new Uint8Array(0)
  let count = 0
  function put(value: number, bits: number): BitWriter {
    const size = Math.ceil((count + bits) / 8)
    if (size > maxBytes) throw new RangeError("bit writer capacity exceeded")
    if (size > data.length) {
      const next = new Uint8Array(Math.min(maxBytes, Math.max(size, data.length * 2, 16)))
      next.set(data)
      data = next
    }
    while (bits) {
      const offset = count % 8
      const n = Math.min(bits, 8 - offset)
      const i = Math.floor(count / 8)
      data[i] = data[i]! | ((value & ((1 << n) - 1)) << offset)
      value = Math.floor(value / (1 << n))
      count += n
      bits -= n
    }
    return writer
  }
  const writer: BitWriter = {
    get bitLength() { return count },
    flag(value) {
      if (typeof value !== "boolean") throw new TypeError("expected a boolean flag")
      return put(value ? 1 : 0, 1)
    },
    uint(value, bits) {
      const period = cycle(bits)
      if (!Number.isSafeInteger(value) || value < 0 || value >= period) throw new RangeError("unsigned integer outside field range")
      return put(value, bits)
    },
    sint(value, bits) {
      const period = cycle(bits)
      if (!Number.isSafeInteger(value) || value < -period / 2 || value >= period / 2) throw new RangeError("signed integer outside field range")
      return put(value < 0 ? value + period : value, bits)
    },
    quantized(value, low, high, bits) {
      const maximum = levels(low, high, bits)
      if (!Number.isFinite(value) || value < low || value > high) throw new RangeError("value outside quantization range")
      const scaled = ((value - low) / (high - low)) * maximum
      return put(Math.floor(scaled + 0.5), bits)
    },
    finish() { return data.slice(0, Math.ceil(count / 8)) },
  }
  return writer
}

export function bitReader(bytes: Uint8Array | ArrayBuffer, bitLength?: number): BitReader {
  const data = bytes instanceof Uint8Array ? bytes : bytes instanceof ArrayBuffer ? new Uint8Array(bytes) : null
  if (!data) throw new TypeError("expected packed bytes")
  const total = data.length * 8
  const length = bitLength ?? total
  function padded(bits: number): boolean {
    if (bits > total || total - bits >= 8) return false
    return bits % 8 === 0 || (data![Math.floor(bits / 8)]! >>> (bits % 8)) === 0
  }
  if (!Number.isSafeInteger(length) || length < 0 || !padded(length)) throw new RangeError("incorrect packed length or padding")
  let at = 0
  function take(bits: number): number {
    if (bits > length - at) throw new RangeError("truncated packed value")
    let value = 0, scale = 1
    while (bits) {
      const offset = at % 8
      const n = Math.min(bits, 8 - offset)
      value += ((data![Math.floor(at / 8)]! >>> offset) & ((1 << n) - 1)) * scale
      scale *= 1 << n
      bits -= n
      at += n
    }
    return value
  }
  return {
    get remaining() { return length - at },
    flag() { return take(1) !== 0 },
    uint(bits) { cycle(bits); return take(bits) },
    sint(bits) {
      const period = cycle(bits)
      const code = take(bits)
      return code >= period / 2 ? code - period : code
    },
    quantized(low, high, bits) {
      const maximum = levels(low, high, bits)
      const code = take(bits)
      return code === 0 ? low : code === maximum ? high : Math.min(high, low + (code / maximum) * (high - low))
    },
    finish() {
      if (at === length || (bitLength === undefined && padded(at))) return
      throw new RangeError("unconsumed packed data or nonzero padding")
    },
  }
}
