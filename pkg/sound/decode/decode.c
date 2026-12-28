/* Decodes whole sound files that are in memory: OGG Vorbis with stb_vorbis, and MP3 with dr_mp3. */
#define STB_VORBIS_NO_STDIO
#define STB_VORBIS_NO_PUSHDATA_API
#include "stb_vorbis.c"
#define DR_MP3_IMPLEMENTATION
#define DR_MP3_NO_STDIO
#include "dr_mp3.h"

#include <stdint.h>
#include <stdlib.h>

/* Frames that one call of a decoder gives. */
#define STEP 16384

/* The samples of a file, one or two for each frame. */
typedef struct { int16_t *samples; int64_t frames, room; int32_t channels, rate; } Sound;

/* Makes room for one more step. */
static int grow(Sound *s) {
    if (s->frames + STEP <= s->room) return 1;
    int64_t room = s->room * 2 + STEP * 8;
    int16_t *more = realloc(s->samples, (size_t)(room * s->channels) * sizeof(int16_t));
    if (!more) return 0;
    s->samples = more;
    s->room = room;
    return 1;
}

static int read_vorbis(Sound *s, const uint8_t *bytes, size_t length, int64_t most) {
    int error = 0;
    stb_vorbis *v = stb_vorbis_open_memory(bytes, (int)length, &error, NULL);
    if (!v) return 0;
    stb_vorbis_info info = stb_vorbis_get_info(v);
    s->rate = (int32_t)info.sample_rate;
    s->channels = info.channels > 1 ? 2 : 1;
    while (s->frames <= most && grow(s)) {
        int n = stb_vorbis_get_samples_short_interleaved(v, s->channels, s->samples + s->frames * s->channels, STEP * s->channels);
        if (n <= 0) break;
        s->frames += n;
    }
    stb_vorbis_close(v);
    return 1;
}

static int read_mp3(Sound *s, const uint8_t *bytes, size_t length, int64_t most) {
    drmp3 *m = malloc(sizeof(drmp3));
    if (!m) return 0;
    if (!drmp3_init_memory(m, bytes, length, NULL)) { free(m); return 0; }
    s->rate = (int32_t)m->sampleRate;
    s->channels = m->channels > 1 ? 2 : 1;
    while (s->frames <= most && grow(s)) {
        drmp3_uint64 n = drmp3_read_pcm_frames_s16(m, STEP, s->samples + s->frames * s->channels);
        if (n == 0) break;
        s->frames += (int64_t)n;
    }
    drmp3_uninit(m);
    free(m);
    return 1;
}

/* Decodes a file up to a little more than `most` frames. Returns 0 when it is none of that kind. */
uint64_t ichor_sound_open(const uint8_t *bytes, size_t length, int32_t is_mp3, int64_t most) {
    if (length > INT32_MAX) return 0;
    Sound *s = calloc(1, sizeof(Sound));
    if (!s) return 0;
    if (!(is_mp3 ? read_mp3 : read_vorbis)(s, bytes, length, most)) { free(s->samples); free(s); return 0; }
    return (uint64_t)(uintptr_t)s;
}

/* 0: its frames. 1: its channels. 2: its rate. */
int64_t ichor_sound_fact(uint64_t sound, int32_t which) {
    const Sound *s = (const Sound *)(uintptr_t)sound;
    return which == 0 ? s->frames : which == 1 ? s->channels : s->rate;
}

void ichor_sound_samples(uint64_t sound, int16_t *to) {
    const Sound *s = (const Sound *)(uintptr_t)sound;
    memcpy(to, s->samples, (size_t)(s->frames * s->channels) * sizeof(int16_t));
}

void ichor_sound_drop(uint64_t sound) {
    Sound *s = (Sound *)(uintptr_t)sound;
    free(s->samples);
    free(s);
}
