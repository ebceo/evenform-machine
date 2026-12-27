# Video engine

Draws the Evenform reels in code: canvas in Chromium, 1080 x 1920, 30 frames a second. No paid tool.

1. Make `work/NN/` with `script.json` (one spoken line per item), `scenes.js`, `fx.py` and `cfg.json` (`{"recap": index of the "Save this" line}`).
   Copy the closest reel in `examples/` for the format, then draw new scenes: never reuse the pictures of another reel.
2. `python3 video/build.py` lists the steps: `new`, `voice`, `time`, `look`, `film`, `listen`.

- `head.js`: the drawing library (people, props, light, text). `tail.js`: camera, transitions, bloom, recap card.
- `scenes.js`: `SH` is the list of shots: `t` start, `tr` transition (`cut`, `whip`, `zoom`, `up`), `cam` zoom from and to, `draw(t)`, `tx` texts `[from, y, rows]`.
  `w[line][word]` is the second a word is spoken, `C2(line)` the start of a line. `RECAP(t, b)` draws the last card.
- `fx.py`: sounds of this reel, `add(second, sound, volume)`. Transitions, recap and button already have theirs.
- Text stays between y 300 and 760, x 115 and 965. The whole hook is on the first frame. A new picture at least every 2 seconds.
- Voice: Pocket TTS (see Credits in the main README). Word times: `words.py` in `kit/` of [claude-animation-skills](https://github.com/artemnovitckii/claude-animation-skills), after `bash kit/setup.sh --voice`.
