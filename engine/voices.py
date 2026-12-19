"""Send narrator voice samples to Telegram so the owner can pick one (free edge-tts voices)."""
import asyncio
import os
import tempfile

import edge_tts

from common import load_state, save_state, tg, tg_chat_id, tg_send

VOICES = ["en-US-ChristopherNeural", "en-US-GuyNeural", "en-US-AndrewNeural",
          "en-US-BrianNeural", "en-US-EricNeural", "en-GB-RyanNeural"]
LINE = ("Two guys want to get in shape before New Year. The first one waits for motivation. "
        "The second one just walks for ten minutes.")


async def make(voice, path):
    await edge_tts.Communicate(LINE, voice, rate="-6%", pitch="-3Hz").save(path)


state = load_state()
chat = tg_chat_id(state)
tg_send(state, "🎙 Voci per i Reel: ascoltale e rispondimi in chat qui con il nome di quella che preferisci.")
tmp = tempfile.mkdtemp()
for v in VOICES:
    p = os.path.join(tmp, f"{v}.mp3")
    asyncio.run(make(v, p))
    with open(p, "rb") as f:
        tg("sendAudio", chat_id=chat, files={"audio": f}, title=v, performer="Evenform voice test")
save_state(state)
