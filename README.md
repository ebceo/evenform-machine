# Evenform machine

Makes up to three @even.form reels a day (`reels_per_day`), asks for approval on Telegram and publishes it on Instagram.

| When (Rome) | What | Where |
|---|---|---|
| 11:55 | Makes the next reels in `ideas.md` with `/evenform-reel` (`automation/daily-reel.md`) | Claude scheduled task |
| within about a minute | Hears a button or message on Telegram and starts `tick` | `automation/bell.js` on Cloudflare |
| at a button, or about hourly without the bell | Sends new reels to Telegram, reads buttons and replies | `tick` workflow |
| 13:00, 18:30, 21:30 (`post_times`) | Publishes the oldest approved reel, one each time | the bell, with the `publish` workflow as a reserve |
| Monday | Renews the Instagram token | `refresh-token` workflow |

GitHub often starts scheduled runs late, so without the bell a button press can take up to an hour to be read.
To read it now: Actions > tick > Run workflow.

## The bell
A free Cloudflare Worker with the code of `automation/bell.js` and the Cron Trigger `* * * * *`.
Its three secrets are saved in Cloudflare only: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` and `GITHUB_TOKEN`
(fine-grained, this repo only, "Actions: read and write"). If it stops, everything still works, only slower.

## On Telegram
- **✅ Publish** approves the reel for the first free posting time.
- **🔁 Redo** has it made again. Reply with what should change, if you like.
- **✏️ Edit caption**: reply with the full new text. Replying straight to the video works too, if the text has hashtags.
- `/new`, then a title on the first line and the script below it, adds a script to `ideas.md` (public, like the rest of this repo).
  Use the title of an idea that has no script yet to fill that one in.
- `/status` lists the reels that are waiting.

## Free guide
Who comments `guide_keyword` (config.json) on a post gets one private message with `guide_url`, at the next `tick`.
The Meta app must be published (Live). People are remembered only as keyed hashes. An empty `guide_url` turns it off.
Off since 22 Dec 2026: Beacons answers RESET comments itself. To use it as a backup, set `guide_url` to `https://beacons.ai/evenform`.
To like the recent comments and offer the guide to everyone who commented, once: set `"thank": true` in `state/pipeline.json` and run `tick`.

## Growth
`.claude/skills/evenform-growth` improves every script, video and caption for the right followers, comments and the guide.

Topics are chosen from `strategy/content-map.md`, openings from `strategy/hook-bank.md`.

## Learning
About three days after a reel is out, the bot compares it with our other reels at the same age (`engine/learn.py`) and says on Telegram:
hit (remake with 3 new hooks), normal, or flop (what to change). It needs at least 4 other reels to compare with.
The repo keeps only the verdict; the numbers stay on Telegram.

## Research
Every morning (`research_days`, 0 = Monday) and on `/research`, `engine/research.py` reads the last 30 reels of the pages in `strategy/accounts.json`
through Instagram's official Business Discovery, and lists those with at least 3 times the page's usual views. We study their structure only.

## Daily check
After the last posting time the bot says what worked that day (`engine/health.py`). If no reel was made by 13:30 it warns you,
and a second Claude scheduled task tries again in the afternoon.

## YouTube Shorts
Every reel published on Instagram is posted on YouTube too, and comments with the keyword get the guide link (`engine/youtube.py`).
Off until these three secrets exist: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.
1. console.cloud.google.com: new project, enable "YouTube Data API v3".
2. OAuth consent screen: External, then "Publish app". In "Testing" the token stops after 7 days.
3. Credentials: OAuth client ID, type "Web application", redirect URI `https://developers.google.com/oauthplayground`.
4. developers.google.com/oauthplayground: gear icon, "Use your own OAuth credentials". Scope
   `https://www.googleapis.com/auth/youtube.force-ssl`. Sign in with the channel's Google account, then "Exchange authorization code for tokens".
5. Save the client ID, the client secret and the refresh token as secrets in GitHub. Never write them in a file or a chat.

## Facebook Reels
Every reel published on Instagram is posted on the Facebook Page too (`engine/facebook.py`).
Off until these two secrets exist: `FB_PAGE_ID` and `FB_PAGE_TOKEN`, a Page access token of someone who can create content
on the Page, with `pages_show_list`, `pages_read_engagement` and `pages_manage_posts`.

## TikTok
TikTok lets a new, unaudited app post only privately. With `"tiktok_by_hand": true` in `config.json`, the bot replies to each published
video on Telegram with the TikTok text, to post it by hand (`engine/tiktok.py`).

## Numbers
After `stats_time` (config.json) the bot sends followers, reach and the last three reels; on Mondays also the week.
`/stats` asks for them at any time; `/stats instagram`, `/stats facebook` or `/stats youtube` (also `ig`, `fb`, `yt`) for one channel. YouTube and Facebook follow in their own messages (`engine/channels.py`);
Facebook views need a Page token that also has `read_insights` and `pages_manage_engagement`. The history is encrypted (`state/stats.enc`), because this repo is public.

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

Tests: `python -m unittest discover tests` and `node tests/test_bell.mjs`

## Credits

Voice: [Pocket TTS](https://huggingface.co/kyutai/pocket-tts-without-voice-cloning) by Kyutai (CC BY 4.0), voice `bill_boerst` from [kyutai/tts-voices](https://huggingface.co/kyutai/tts-voices) (CC0).
