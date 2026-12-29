#!/bin/sh
# Turns the rendered 1080 x 2328 frames into the film files and the still behind them.
# Usage: encode.sh FRAMES_DIR SITE_DIR   (needs ffmpeg with libx264 and libvpx-vp9)
# intro.mp4 is the sharp film. intro.webm is the light copy, for slow connections and for phones that get stuck on the first.
set -e; F="$1/f%04d.png"; O="$2"
C="-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv"
# a slight glow around the lights, then a touch of sharpening and ordinary video colours
G="format=gbrp,split[a][b];[b]curves=all='0/0 .8/0 1/.4',scale=270:582,gblur=sigma=4,scale=1080:2328:flags=bilinear[c];[a][c]blend=all_mode=screen"
E="unsharp=3:3:0.35:3:3:0,scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p"
ffmpeg -v error -y -framerate 24 -i "$F" -filter_complex "[0:v]$G,$E" -c:v libx264 -preset veryslow -profile:v high -bf 0 -refs 2 -g 48 -crf 23 -maxrate 6000k -bufsize 6000k $C -movflags +faststart -an "$O/intro.mp4"
ffmpeg -v error -y -framerate 24 -i "$F" -filter_complex "[0:v]$G,scale=720:1552:flags=lanczos,$E" -c:v libvpx-vp9 -crf 38 -b:v 0 -g 48 -cpu-used 2 -row-mt 1 $C -an "$O/intro.webm"
ffmpeg -v error -y -i "$O/intro.mp4" -frames:v 1 -q:v 4 "$O/poster.jpg"
