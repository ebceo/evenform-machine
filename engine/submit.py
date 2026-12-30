"""Hand a finished reel to the pipeline: check it, store it on the draft release, queue it for Telegram.

python engine/submit.py VIDEO.mp4 CAPTION.txt --id 02 --slug sleep-needs --title "..." --rev 1 --style evenform
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

import handoff
from caption import problems
from common import CFG, INBOX, git_push, now, upload_asset


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,width,height,pix_fmt:format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    return video, any(s["codec_type"] == "audio" for s in data["streams"]), float(data["format"]["duration"])


def shrink(src, dst, seconds):
    """Two-pass H.264 aimed a little under the size limit."""
    kbps = int(CFG["max_video_mb"] * 0.94 * 8192 / seconds) - 160
    with tempfile.TemporaryDirectory() as d:
        base = ["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-c:v", "libx264", "-preset", "slow",
                "-pix_fmt", "yuv420p", "-b:v", f"{kbps}k", "-passlogfile", f"{d}/pass"]
        subprocess.run([*base, "-pass", "1", "-an", "-f", "null", os.devnull], check=True)
        subprocess.run([*base, "-pass", "2", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", dst], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("caption")
    ap.add_argument("--id", required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--rev", type=int, default=1)
    ap.add_argument("--style", required=True, help='main style, then the second one if there is one: "kurzgesagt, graph"')
    ap.add_argument("--cover", type=float, help="second of the video to show on the profile")
    ap.add_argument("--test", action="store_true", help="test clip: can never be published")
    ap.add_argument("--trial", action="store_true", help="Instagram trial reel: shown only to non-followers")
    a = ap.parse_args()

    text = open(a.caption, encoding="utf-8").read().strip()
    bad = problems(text) + (["over 1,024 characters (Telegram limit)"] if len(text) > 1024 else [])
    video, sound, seconds = probe(a.video)
    if (video["width"], video["height"]) != (1080, 1920) or video["codec_name"] != "h264" \
            or video.get("pix_fmt") != "yuv420p":
        bad.append("video must be 1080x1920 H.264 yuv420p")
    if not sound:
        bad.append("video has no sound")
    if not 3 <= seconds <= 90:
        bad.append(f"video is {seconds:.0f} s, expected 3 to 90")
    if a.cover is not None and not 0 <= a.cover < seconds:
        bad.append(f"the cover must be between 0 and {seconds:.0f} s")
    if bad:
        sys.exit("Not submitted:\n- " + "\n- ".join(bad))

    asset = f"evenform_{a.id}_{a.slug}_r{a.rev}.mp4"
    with tempfile.TemporaryDirectory() as d:
        path = a.video
        if os.path.getsize(path) > CFG["max_video_mb"] * 1024 * 1024:
            path = f"{d}/small.mp4"
            shrink(a.video, path, seconds)
        size = os.path.getsize(path) / 1024 / 1024
        if size >= 20:
            sys.exit(f"Not submitted: still {size:.1f} MB after re-encoding")
        extra = {} if a.cover is None else {"cover": a.cover}
        if a.trial:
            extra["trial"] = True
        if os.environ.get("GITHUB_ACTIONS"):
            upload_asset(path, asset)
        else:  # a Claude session: hand the video over encrypted
            extra |= {"sha256": handoff.sha256(path), "handoff": handoff.send(path, asset)}
    (INBOX / f"{a.id}.json").write_text(json.dumps({
        "id": a.id, "rev": a.rev, "title": a.title, "caption": text, "asset": asset, "test": a.test,
        "style": a.style.strip().lower(),
        "submitted_at": now().isoformat(), **extra}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    git_push([f"inbox/{a.id}.json"], f"reel {a.id} r{a.rev}: ready for approval")
    print(f"Submitted {asset} ({size:.1f} MB, {seconds:.1f} s)")


if __name__ == "__main__":
    main()
