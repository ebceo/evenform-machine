#!/bin/bash
# Writes test.mp4 and caption.txt to the given folder.
set -e
mkdir -p "$1"
D="font=Sans:fontcolor=0xFAFAFA:x=(w-text_w)/2"
ffmpeg -y -loglevel error -f lavfi -i color=c=0x041729:s=1080x1920:r=24:d=6 -f lavfi -i sine=f=330:d=6 \
  -vf "drawtext=$D:fontsize=150:y=560:text='DRY RUN',drawtext=$D:fontsize=54:y=800:text='Evenform pipeline test'" \
  -af volume=0.1 -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest "$1/test.mp4"
cat > "$1/caption.txt" <<'T'
DRY RUN: this is a test of the Evenform pipeline.

Save this message until the test is done.
Do all three buttons work?
Comment RESET for the free 7-Day Reset Guide

#selfimprovement #healthyhabits #productivity #dailyroutine #discipline
T
