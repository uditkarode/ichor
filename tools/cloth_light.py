# /// script
# requires-python = ">=3.12"
# ///
"""Checks that cloth gives back the color that it was given: sums up the light that shaders/core/cloth.h sends to all sides, by running that file itself.

    python3 tools/cloth_light.py

For each fabric and three colors, dark, colorful and nearly white, it prints for red and blue what the cloth gives back of light from all sides without
what it mirrors, over its color, and what a color meter sees, which lights from 45 degrees and looks from straight ahead. The last two numbers are the
most that it gives back towards one side with all that it mirrors, and how far off the sum over directions is that paths pick. It fails where the first
is more than 2% off, where the meter sees red and blue differ by more than 25%, or where cloth gives back much more than arrives. It needs clang++, which knows
vectors as shaders do.
"""

import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

# What the shaders take from their language.
BEFORE = r"""
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#define SHARED_CONST static const
#define OUT(T) T&
#define INOUT(T) T&
#define FRAME int F
typedef uint32_t uint;
typedef float float2_ __attribute__((ext_vector_type(2)));
typedef float float3_ __attribute__((ext_vector_type(3)));
typedef float float4_ __attribute__((ext_vector_type(4)));
#define float2(...) make2(__VA_ARGS__)
#define float3(...) make3(__VA_ARGS__)
"""

MAIN = r"""
struct Sum { float3_ back; float most; };

float3_ whole(Cloth c, float3_ body, float3_ v, float3_ l) {
    const float3_ n = {0.0f, 0.0f, 1.0f};
    float chance, nol = l.z, nov = v.z;
    float3_ threads = threads_eval(c, n, v, l, nol, nov, chance);
    return threads + loose_eval(c, turned_share(c.onward, dot(v, l)), nol, nov) + body * cloth_past(c, nov) * cloth_past(c, nol) * (nol * INV_PI);
}

int main() {
    const char* names[] = {NAMES};
    const float3_ colors[] = {{0.03f, 0.04f, 0.06f}, {0.40f, 0.12f, 0.03f}, {0.95f, 0.93f, 0.90f}};
    const int rings = 96, turns = 192, eyes = 24;
    int wrong = 0;
    for (uint fabric = 1; fabric < FABRICS; fabric++) {
        if (!is_cloth(fabric)) continue;
        for (float3_ color : colors) {
            float3_ body, all = {0.0f, 0.0f, 0.0f};
            Cloth c = make_cloth(fabric, color, float3_{1.0f, 0.0f, 0.0f}, threads_of(fabric).warp, 1.0f, body), dull = c;
            dull.mirrors = 0.0f;
            float most = 0.0f, off = 0.0f;
            uint rng = 1u;
            for (int i = 0; i < eyes; i++) {
                float nov = (i + 0.5f) / eyes, side = std::sqrt(1.0f - nov * nov), way = TAU * std::fmod(i * 0.6180340f, 1.0f);
                float3_ v = {side * std::cos(way), side * std::sin(way), nov}, back = {0.0f, 0.0f, 0.0f}, inside = back;
                for (int j = 0; j < rings; j++)
                    for (int k = 0; k < turns; k++) {
                        float z = (j + 0.5f) / rings, r = std::sqrt(1.0f - z * z), phi = TAU * (k + 0.5f) / turns;
                        float3_ l = {r * std::cos(phi), r * std::sin(phi), z};
                        back += whole(c, body, v, l) * (TAU / (rings * turns));
                        inside += whole(dull, body, v, l) * (TAU / (rings * turns));
                    }
                most = std::max(most, std::max(back.x, std::max(back.y, back.z)));
                all += inside * (2.0f * nov / eyes);
                // The same for the threads alone, by directions as paths pick them.
                float3_ picked = {0.0f, 0.0f, 0.0f}, n = {0.0f, 0.0f, 1.0f};
                const int picks = 4096;
                for (int j = 0; j < picks; j++) {
                    float a = random(rng), b = random(rng), chance;
                    float3_ l = threads_direction(c, n, v, float3_{a, b, random(rng)}), f = threads_eval(c, n, v, l, l.z, nov, chance);
                    picked += f / std::max(chance, 1e-9f) / picks;
                }
                float3_ said = threads_albedo(c, nov);
                off += std::fabs(picked.y - said.y) / eyes / std::max(said.y, 1e-6f);
            }
            float3_ meter = {0.0f, 0.0f, 0.0f};
            for (int k = 0; k < turns; k++) {
                float phi = TAU * (k + 0.5f) / turns, half_ = std::sqrt(0.5f);
                meter += whole(c, body, float3_{0.0f, 0.0f, 1.0f}, float3_{half_ * std::cos(phi), half_ * std::sin(phi), half_}) * (PI / half_ / turns);
            }
            float red = all.x / color.x, blue = all.z / color.z, hue = (meter.x / color.x) / (meter.z / color.z);
            bool fails = std::fabs(red - 1.0f) > 0.02f || std::fabs(blue - 1.0f) > 0.02f || std::fabs(hue - 1.0f) > 0.25f || most > 1.1f || off > 0.15f;
            std::printf("%-9s of %.2f %.2f %.2f gives back %.3f %.3f, meter %.2f %.2f, most %.2f, paths off by %.0f%%%s\n", names[fabric], color.x, color.y, color.z, red, blue, meter.x / color.x, meter.z / color.z, most, off * 100.0f, fails ? "  WRONG" : "");
            wrong += fails;
        }
    }
    return wrong > 0;
}
"""

HELP = r"""
inline float2_ make2(float x) { return {x, x}; }
inline float2_ make2(float x, float y) { return {x, y}; }
inline float3_ make3(float x) { return {x, x, x}; }
inline float3_ make3(float x, float y, float z) { return {x, y, z}; }
inline float3_ make3(float2_ a, float z) { return {a.x, a.y, z}; }
inline float sqrt(float x) { return std::sqrt(x); }
inline float pow(float x, float y) { return std::pow(x, y); }
inline float3_ pow(float3_ a, float3_ b) { return {std::pow(a.x, b.x), std::pow(a.y, b.y), std::pow(a.z, b.z)}; }
inline float3_ exp(float3_ a) { return {std::exp(a.x), std::exp(a.y), std::exp(a.z)}; }
inline float abs(float x) { return std::fabs(x); }
inline float min(float a, float b) { return a < b ? a : b; }
inline float max(float a, float b) { return a > b ? a : b; }
inline float3_ min(float3_ a, float3_ b) { return {min(a.x, b.x), min(a.y, b.y), min(a.z, b.z)}; }
inline float3_ max(float3_ a, float3_ b) { return {max(a.x, b.x), max(a.y, b.y), max(a.z, b.z)}; }
inline float clamp(float x, float a, float b) { return min(max(x, a), b); }
inline float3_ clamp(float3_ x, float3_ a, float3_ b) { return min(max(x, a), b); }
inline float saturate(float x) { return clamp(x, 0.0f, 1.0f); }
inline float3_ saturate(float3_ x) { return clamp(x, make3(0.0f), make3(1.0f)); }
inline float mix(float a, float b, float t) { return a + (b - a) * t; }
inline float dot(float3_ a, float3_ b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline float3_ cross(float3_ a, float3_ b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
inline float3_ normalize(float3_ a) { return a / std::sqrt(dot(a, a)); }
"""


def functions(path, names):
    """The lines of these functions and numbers of a shader."""
    text, out = path.read_text(), []
    for name in names:
        found = re.search(rf"^#define {name} [^\n]*$|^\w+ {name}\([^\n]*\}}$|^\w+ {name}\(.*?^\}}$", text, re.M | re.S)
        if not found:
            sys.exit(f"{path} has no {name}")
        out.append(found[0])
    return "\n".join(out) + "\n"


def typed(text):
    """float2 and float3 as types, where they are not called."""
    return re.sub(r"\b(float[23])\b(?!\()", r"\1_", text)


def main():
    core = ROOT / "shaders/core"
    ids = re.findall(r"^#define (?:FABRIC_(\w+)|FABRICS|NO_FABRIC) (\d+)u$", (core / "fabrics.h").read_text(), re.M)
    names = {int(number): name.lower() for name, number in ids if name}
    ids = "".join(f"#define FABRIC_{name.upper()} {number}u\n" for number, name in names.items()) + f"#define NO_FABRIC 0u\n#define FABRICS {len(names) + 1}u\n"
    math = functions(core / "math.h", ["PI", "INV_PI", "TAU", "sq", "pow5", "max3", "basis", "to_world", "random", "sample_disk", "sample_cosine"])
    code = BEFORE + HELP + ids + typed(math + (core / "threads.h").read_text() + (core / "cloth.h").read_text()) + MAIN.replace("NAMES", ", ".join(f'"{n}"' for n in ["none", *(names[i] for i in sorted(names))]))
    with tempfile.TemporaryDirectory() as folder:
        source, program = pathlib.Path(folder) / "cloth.cpp", pathlib.Path(folder) / "cloth"
        source.write_text(code)
        built = subprocess.run(["clang++", "-std=c++20", "-O2", "-Wno-everything", "-o", program, source])
        sys.exit(built.returncode or subprocess.run([program]).returncode)


if __name__ == "__main__":
    main()
