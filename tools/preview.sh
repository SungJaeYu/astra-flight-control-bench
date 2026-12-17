#!/bin/sh
set -eu
# Extract the 15-second approach at its original movie playback speed.
ffmpeg -hide_banner -loglevel error -y -ss 11 -t 15 -i demo/low/Astra-Flight-Control.mp4 \
 -filter_complex_threads 1 -filter_complex '[0:v]fps=9,scale=720:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=100:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle' \
 -loop 0 demo/low/approach.gif
