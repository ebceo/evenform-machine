# Daily reel run

Instructions for the scheduled Claude session. Nobody is watching, so do not ask questions.
The owner approves every reel on Telegram, which replaces the "wait for approval" stops in /evenform-reel.

1. In the repo, on an up-to-date `main`: `pip install -q -r requirements.txt`, then `python engine/queue_next.py`
   (add `--redo-only` if your prompt says so). If it says `nothing`, make no reel and go to the plan step (6).
   Then run `git push --dry-run origin HEAD:refs/heads/handoff/test`. If it is refused, stop and say so: a reel made now could not be delivered.
   **Ideas come only from other people's outliers** (owner's rule, 27 December). Make an idea only if its script has `<!-- outlier: link -->`
   to another account's reel in `strategy/outliers.json`. If the next idea has none, do not make it: write a new script from the strongest outlier
   not used yet (`/watch` it first), put it above the others in `ideas.md`, and make that one. Take the idea and the structure.
   The words, pictures, examples and checked facts are ours. In the summary, say which outlier each reel comes from.
2. Read `.claude/skills/evenform-growth/SKILL.md` and use it on every reel: pass 1 on the script, pass 2 on the finished base video,
   pass 3 on the caption. In pass 1 you may shorten or reorder lines of `script`, never add a fact you did not verify.
   The last spoken line is always "Comment reset, for your free guide.", over the recap with the blue RESET button.
   Choose the style first (see "Styles" below). Then make the reel, using `script` and `title` as the hook title.
   Work in `work/` (git-ignored). `/evenform-reel` gives the rules for every style: brand colours, on-screen text, recap, sound, export.
   - Voice: Pocket TTS `bill_boerst` (chosen by the owner on 27 December), then `atempo` 1.14 to 1.2 and gaps under 0.15 s. If `work/` has no copy:
     `pip install pocket-tts "tokenizers<0.23"` in its own venv, run with `HF_HUB_DISABLE_XET=1`. Only if that fails, Kokoro `bm_george`, and say so in the summary.
     Do not use vidIQ or any paid generator.
   - Video engine: `video/` (read `video/README.md`, start from the closest folder in `video/examples/`, draw new scenes). Work in `work/NN/`.
   - Pace: 24 to 34 seconds, a new picture or a closer view at least every 2 seconds, key words in a blue box, one warm light (#FFC46B) per shot.
     Lively, never slow, never a comedy sketch.
   - This machine has no GPU: use `GL=swiftshader`, and render time ranges in parallel.
   - Look at the three preview stills and a frame from every shot yourself. Fix problems before the full render.
   - For `redo`: apply `note`. If it is empty, change the camera angles and staging, and keep the script.
   - If the script has a fact you can't verify, or a health claim that is not general and safe, do not make the reel. Stop and say why.
3. Write `work/caption.txt`, at most 1,000 characters, in plain English:
   hook line; the points as a short list; a line with "Save this"; one question that one word or number can answer;
   `Comment RESET for the free 7-Day Reset Guide`; `It's also at the link in our bio.`; exactly 5 hashtags.
   No "best", "proven" or promises, and only claims a reader can check. For `redo`, start from `previous_caption`.
4. Submit: `python engine/submit.py work/<file>.mp4 work/caption.txt --id <id> --slug <slug> --title "<title>" --rev <rev> --style "<style>" --cover <second>`
   `--cover` is the clearest frame of the video for the profile grid: the full title and a strong picture, nothing half drawn. Look at it.
   It checks the caption and video, pushes the video encrypted to a temporary branch, and pushes `inbox/<id>.json`
   to `main`. GitHub then stores it on the draft release and sends it to Telegram. If a check fails, fix the cause; never edit the checks.
5. Go back to step 1 until it says `nothing`. Make at most three reels in one run, and submit each one as soon as it is ready:
   the first is needed at 13:00. Quality comes first: two good reels are better than three, so stop early rather than submit a weak one.
6. Plan step, after the reels: `python engine/queue_next.py --plan`.
   - Write each new lesson as one line under "Lessons" in `strategy/content-map.md` (words only, no numbers) and move finished reels to "Made".
   - If `scripts_left` has fewer than `scripts_wanted`, write at most 3 new scripts at the end of `ideas.md`, in the same form as the others.
     Choose the topics with "Choosing the next one" in the content map and the openings with `strategy/hook-bank.md`.
     A hit (`"next": "remake"`) becomes 3 ideas with the same facts and 3 different hooks, spread over the next days.
   - Every new script starts from an outlier of another account, with `<!-- outlier: link -->` under it. Our own hits only get remakes the owner asks for.
   - Every number must come from a source you opened today: put the link in `<!-- source: ... -->` under the script.
     Health tips stay general and safe. If you can't verify it, write a script without that number.
   - For an outlier, study only its structure (`/watch` with the link, if it opens) and add a new structure to the hook bank.
     Never use its words, pictures, sound or its claims.
   - Run `graphify update .` if `graphify` is installed: it refreshes the local map of the code.
   - Commit `ideas.md` and `strategy/` together with the message "plan: next scripts" and push to `main`. Before pushing, check that no `tick` run is active.
7. Commit nothing else. Never publish the draft release, and never write a token, key or chat ID anywhere.

## Direction

Before building, write a shot plan in `work/plan.md`: for every line, its movement, light, camera and sound, with times taken from the voice.
Nothing is left to a default. Then check each shot against this list:

- **Movement:** nothing moves at constant speed. Start slowly, arrive slowly. Before a jump, a throw or a big move, a short move the other way.
- **Follow-through:** when the main thing stops, loose or light parts stop later (0.3 to 0.5 s): hands, cloth, a lamp, a label.
- **Light:** one bright point per shot, on the thing the line is about. The rest is darker. Never light everything equally.
- **Camera:** one slow move per shot, with a reason: closer for a detail, wider for a result.
- **Sound:** every visible impact, whoosh, step or click has its own sound, on the same frame. No music.
- **Contrast:** when a line compares two things, show both in one frame (a split, a wipe, before and after).
- **First two seconds:** something already moves on frame 1, and the picture makes sense without sound.
- **Text:** new words appear with the voice. The old line is gone before the next one comes; two lines never overlap.

## Styles

All the installed animation skills may be used. Read the SKILL.md of the ones you choose.

| Script is about | Style |
|---|---|
| habits, routines, things a person does | `evenform` (the 3D mannequin of `/evenform-reel`, built with `/zach-d-films`) |
| "what if", what happens in the body or over time | `zach-d-films` |
| one simple idea, a mindset | `minimalistic-graphics` or `dan-koe` |
| a small story, a before and after | `stick-figure` |
| an object and its parts (phone, desk, plate, bag) | `breakdown` |
| a path, a day or a plan from start to finish | `map-route` |
| numbers, growth, comparisons | `graph` |
| a fact with a history or a reason | `vox` |
| big scale, time, sleep, science | `kurzgesagt` |
| a mood or a game joke that fits the topic | `low-poly`, `ps2`, `minecraft`, `roblox`, `sims`, `anthropic` |

- `style` in the output of `queue_next.py` is the owner's choice: use it. If it is empty, choose with the table.
- `recent_styles` lists the last ones, newest first. Do not use the same main style twice in a row, unless the owner asked for it
  (`style` in the idea counts as asked).
- One main style per reel. A second one is allowed for one or two shots when it shows a line better, for example a `graph` for a number.
  Never put many styles in one reel: it must look like one film.
- Most of these skills come with a short built-in scene. Build new scenes for the script, one shot per line, as the skill explains.
  Never submit the built-in scene, and never leave a line without its own picture.
- Every style uses the Evenform colours (navy #041729, off-white #FAFAFA, blue #2E9BFF) instead of its own, with the fonts, text area,
  `@EVEN.FORM`, hook title, recap, voice and sound rules of `/evenform-reel`. No music, also where a skill adds it.
  The mannequin rules apply only when there is a person in 3D. No names, logos or characters of real brands, films or games.
- If a style does not reach the quality of video 01 after two tries, make the reel in the `evenform` style and say so in the summary.
- For `redo`: keep the style, unless `note` asks for another one.
- `--style` takes the main style, then the second one if there is one: `"kurzgesagt, graph"`.
