# Daily reel run

Instructions for the scheduled Claude session. Nobody is watching, so do not ask questions.
The owner approves every reel on Telegram, which replaces the "wait for approval" stops in /evenform-reel.

1. In the repo, on an up-to-date `main`: `pip install -q -r requirements.txt`, then `python engine/queue_next.py`
   (add `--redo-only` if your prompt says so). If it says `nothing`, stop there.
   Then run `git push --dry-run origin HEAD:refs/heads/handoff/test`. If it is refused, stop and say so: a reel made now could not be delivered.
2. Make the reel with `/evenform-reel`, using `script` word for word and `title` as the hook title. Work in `work/` (git-ignored).
   - Voice: Kokoro `bm_george`, speed 1.0. Do not use vidIQ or any paid generator.
   - This machine has no GPU: use `GL=swiftshader`, and render time ranges in parallel.
   - Look at the three preview stills and a frame from every shot yourself. Fix problems before the full render.
   - For `redo`: apply `note`. If it is empty, change the camera angles and staging, and keep the script.
   - If the script has a fact you can't verify, or a health claim that is not general and safe, do not make the reel. Stop and say why.
3. Write `work/caption.txt`, at most 1,000 characters, in plain English:
   hook line; the points as a short list; a line with "Save this"; one question;
   `Comment RESET for the free 7-Day Reset Guide`; exactly 5 hashtags.
   No "best", "proven" or promises, and only claims a reader can check. For `redo`, start from `previous_caption`.
4. Submit: `python engine/submit.py work/<file>.mp4 work/caption.txt --id <id> --slug <slug> --title "<title>" --rev <rev>`
   It checks the caption and video, pushes the video encrypted to a temporary branch, and pushes `inbox/<id>.json`
   to `main`. GitHub then stores it on the draft release and sends it to Telegram. If a check fails, fix the cause; never edit the checks.
5. Go back to step 1 once: after a redo, the day's new reel still has to be made. Make at most two reels in one run.
6. Commit nothing else. Never publish the draft release, and never write a token, key or chat ID anywhere.
