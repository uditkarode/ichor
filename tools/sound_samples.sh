#!/bin/sh
# Makes the sound files that the tests of pkg/sound and pkg/game read: tones and noise, with ffmpeg.
set -eu
cd "$(dirname "$0")/../pkg/sound/samples"
make() { ffmpeg -v error -y -f lavfi -i "$1" -bitexact -map_metadata -1 $2 "$3"; }
tone="aevalsrc=0.5*sin(2*PI*1000*t):d=0.3:s"
both="aevalsrc=0.5*sin(2*PI*1000*t)|0.5*sin(2*PI*1000*t):d=0.3:s"
make "$tone=48000" "-c:a pcm_s16le" tone_16.wav
make "$tone=48000" "-c:a pcm_u8" tone_8.wav
make "$both=48000" "-c:a pcm_s24le" tone_24.wav
make "$both=48000" "-c:a pcm_f32le" tone_float.wav
make "$tone=44100" "-c:a pcm_s16le" tone_44100.wav
make "$tone=96000" "-c:a pcm_s16le" tone_96000.wav
make "$both=44100" "-c:a vorbis -strict -2 -q:a 8" tone.ogg
make "$both=44100" "-c:a libmp3lame -b:a 128k" tone.mp3
make "anoisesrc=d=0.5:c=pink:a=0.5:r=44100:seed=1,aformat=channel_layouts=stereo" "-c:a vorbis -strict -2" noise.ogg
