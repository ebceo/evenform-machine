# Evenform machine

Makes one @even.form reel a day, asks for approval on Telegram and publishes it on Instagram.

| When (Rome) | What | Where |
|---|---|---|
| 10:00 | Makes the next reel in `ideas.md` with `/evenform-reel` (`automation/daily-reel.md`) | Claude scheduled task |
| about every 15 min | Sends new reels to Telegram, reads buttons and replies | `tick` workflow |
| 18:30 | Publishes the oldest approved reel, one a day | `publish` workflow |
| Monday | Renews the Instagram token | `refresh-token` workflow |

GitHub often starts scheduled runs late, so a button press can take up to an hour to be read.
To read it now: Actions > tick > Run workflow.

## On Telegram
- **✅ Publish** approves the reel for the next 18:30.
- **🔁 Redo** has it made again. Reply with what should change, if you like.
- **✏️ Edit caption**: reply with the full new text. Replying straight to the video works too, if the text has hashtags.
- `/new`, then a title on the first line and the script below it, adds a script to `ideas.md` (public, like the rest of this repo).
  Use the title of an idea that has no script yet to fill that one in.
- `/status` lists the reels that are waiting.

## Free guide
Who comments `guide_keyword` (config.json) on a post gets one private message with `guide_url`, at the next `tick`.
The Meta app must be published (Live). People are remembered only as keyed hashes. An empty `guide_url` turns it off.
Off since 22 Dec 2026: Beacons answers RESET comments itself. To use it as a backup, set `guide_url` to `https://beacons.ai/evenform`.

## Numbers
After `stats_time` (config.json) the bot sends followers, reach and the last three reels; on Mondays also the week.
`/stats` asks for them at any time. The history is encrypted (`state/stats.enc`), because this repo is public.

## Test
Actions > dry-run > Run workflow sends a test clip with the three buttons. It can never be published.
`check-instagram` tests the token and the upload without posting.

## Real publishing
`publish_enabled` in `config.json` is the master switch. While it is `false`, nothing can reach Instagram.
When it becomes `true`, reels approved during the dry run are sent again for a fresh approval.

## Secrets
Settings > Secrets and variables > Actions > New repository secret:

| Name | Value |
|---|---|
| `TELEGRAM_BOT_TOKEN` | from @BotFather |
| `TELEGRAM_CHAT_ID` | send the bot any message, run `tick`: it replies with your ID |
| `IG_USER_ID` | optional: the Instagram account ID. Without it, it is looked up with the token |
| `IG_ACCESS_TOKEN` | the token generated in the Meta app |
| `SECRETS_PAT` | fine-grained GitHub token, this repo only, "Secrets: read and write". Lets the weekly renewal save the new Instagram token |
| `HANDOFF_KEY` | created by the `setup-key` workflow, never by hand |

This repo and its Actions logs are public. Never put a secret in a file, an issue or a commit.

## Files
`ideas.md` queue, `posted.md` log, `inbox/` submitted reels, `state/pipeline.json` approvals.
`handoff.crt` is the public half of the key that encrypts videos on their way from Claude to GitHub (safe to be public).
Videos are stored on the draft release `reel-drafts`. Keep it a draft: publishing it makes the videos public.

Tests: `python -m unittest discover tests`
