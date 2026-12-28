// What the engine and the helper tell each other over a socket. The pictures are in memory that both have open: the picture to
// paint over, then its motion, then the answer. The first has 4 bytes a pixel in the order blue, green, red, alpha, and so has
// the last. Each has room for a whole picture.
#pragma once
#include <stdint.h>

typedef struct {
    // Two half floats for each pixel of a map of this size: from where something is to where it was a frame ago. Times
    // `motion_scale` they are what DLSS 5 takes.
    uint32_t motion_width, motion_height, reset;
    float motion_scale[2];
    // From 0 to 1.
    float strength;
} Ask;

// The helper also sends one when it is ready, or when it cannot be. `code` is 0 when all is well.
typedef struct {
    int32_t code;
    float ms;
    char what[120];
} Answer;

// Where each of the three pictures begins, in memory pages.
static inline uint64_t picture_bytes(uint32_t width, uint32_t height) { return ((uint64_t)width * height * 4 + 65535) / 65536 * 65536; }
