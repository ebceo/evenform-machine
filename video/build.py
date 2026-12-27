"""Build one reel from its folder (inside work/, which git ignores).

  build.py new DIR              copy the tools next to DIR/script.json, scenes.js, fx.py, cfg.json
  build.py voice DIR            record the voice (2 to 3 minutes, run it in the background)
  build.py time DIR 1.14 '[..]' speed the voice up, set one gap per line, time every word
  build.py look DIR             draw one frame of every shot: DIR/sheet.jpg
  build.py film DIR             sound effects and final video: DIR/final.mp4 (1 to 2 minutes, background)
  build.py listen DIR           write down what the finished video says

PTTS = python of a venv with pocket-tts. KIT = folder with words.py, .venv and models/ (sherpa-onnx parakeet).
"""
import json, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.environ.get("KIT", os.path.expanduser("~/claude-animation-skills/kit"))
PTTS = os.environ.get("PTTS", sys.executable)
TOOLS = ["index.html", "render.mjs", "mid.mjs", "check.mjs", "gaps.py", "words.py", "sfx.py", "speak.py", "listen.py"]
GRADE = "-c:v libx264 -crf 15 -maxrate 3900k -bufsize 7800k -preset medium -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709"
SOUND = '-af "volume=2.7dB,alimiter=limit=0.82:level=0,aresample=48000" -c:a aac -b:a 192k'


def sh(cmd, **env):
    subprocess.run(cmd, shell=True, check=True, env={**os.environ, **env})


def page():
    """head.js + the reel's scenes.js + tail.js, with the real times of the voice."""
    lines = json.load(open("times.json"))["L"]
    vo, end = lines[-1] - .12, json.load(open("cfg.json"))["F"] / 30
    head = open(f"{HERE}/head.js").read()
    for k, v in {"__VO__": vo, "__END__": end, "__CTA__": vo + .1}.items():
        head = head.replace(k, f"{v:.3f}")
    open("reel.js", "w").write(head + open("scenes.js").read() + open(f"{HERE}/tail.js").read())


def new():
    shutil.copytree(f"{HERE}/fonts", "fonts", dirs_exist_ok=True)
    os.makedirs("audio", exist_ok=True)
    for f in TOOLS:
        shutil.copy(f"{HERE}/{f}", f)


def voice():
    sh(f'"{PTTS}" speak.py bill_boerst raw', HF_HUB_DISABLE_XET="1")
    shutil.copy("audio/lines.json", "audio/raw.json")


def time(tempo, gaps):
    tempo = float(tempo)
    sh(f"ffmpeg -v error -y -i audio/raw.wav -af atempo={tempo} audio/vo.wav")
    lines = json.load(open("audio/raw.json"))
    for x in lines:
        x["start"], x["dur"] = round(x["start"] / tempo, 3), round(x["dur"] / tempo, 3)
    json.dump(lines, open("audio/lines.json", "w"))
    sh(f'"{KIT}/.venv/bin/python" "{KIT}/words.py" audio/vo.wav script.json > /dev/null')
    sh(f"python3 gaps.py '{gaps}' && python3 words.py > /dev/null")


def look():
    page()
    sh("node mid.mjs > m.txt 2> t.txt && node check.mjs && rm -rf st && node render.mjs stills 0,$(cat m.txt) st")
    sh("ffmpeg -v error -y -pattern_type glob -i 'st/*.jpg' -vf 'scale=300:-1,tile=8x3' -frames:v 1 sheet.jpg")


def film():
    page()
    sh("node mid.mjs > m.txt 2> t.txt")
    sh(f'"{KIT}/.venv/bin/python" sfx.py')
    n = json.load(open("cfg.json"))["F"]
    jobs = [subprocess.Popen(["node", "render.mjs", "video", str(n * i // 4), str(n * (i + 1) // 4), f"p{i}.mp4"]) for i in range(4)]
    if any([j.wait() for j in jobs]):
        sys.exit("a part of the video did not render")
    open("l.txt", "w").write("".join(f"file 'p{i}.mp4'\n" for i in range(4)))
    sh(f"ffmpeg -y -v error -f concat -safe 0 -i l.txt -i audio/mix.wav -map 0:v -map 1:a {GRADE} {SOUND} -shortest -movflags +faststart final.mp4")
    for i in range(4):
        os.remove(f"p{i}.mp4")
    sh("ffmpeg -hide_banner -nostats -i final.mp4 -af ebur128=peak=true:framelog=quiet -f null - 2>&1 | grep -E 'Duration| I:|Peak:'")


def listen():
    sh(f'"{KIT}/.venv/bin/python" listen.py 2> /dev/null')


if __name__ == "__main__":
    steps = {f.__name__: f for f in (new, voice, time, look, film, listen)}
    if len(sys.argv) < 3 or sys.argv[1] not in steps:
        sys.exit(__doc__)
    os.chdir(sys.argv[2])
    steps[sys.argv[1]](*sys.argv[3:])
