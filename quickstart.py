import os

import assemblyai as aai

config = aai.TTSConfig(
    voice_id="aai-kyla",
    language="english",
    encoding="pcm_mulaw",  # "pcm_alaw" for an A-law trunk
    sample_rate=8000,
)

reply = [
    "Thanks for holding.",
    "Your order number is 481729, and the balance is $1,248.50.",
    "If anything changes, call us at (415) 555-2876.",
]

# One WebSocket session per call, one request per sentence
with aai.TTSSession(config, api_key=os.environ["ASSEMBLYAI_API_KEY"]) as session:
    with open("reply.ulaw", "wb") as out:
        for sentence in reply:
            for chunk in session.speak(sentence):  # raw G.711 mu-law, no header
                out.write(chunk)  # on a live call: send to the carrier at 8,000 bytes/s
