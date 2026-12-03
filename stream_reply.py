"""Stream a reply as 8 kHz mu-law over one WebSocket session and time each sentence.

The same flow as quickstart.py (the snippet in the post), plus the time to
first audio for each sentence, measured from the moment the sentence is sent.

Usage: python stream_reply.py [--alaw]
"""

import os
import sys
import time

import assemblyai as aai

REPLY = [
    "Thanks for holding.",
    "Your order number is 481729, and the balance is $1,248.50.",
    "If anything changes, call us at (415) 555-2876.",
]

BYTES_PER_SECOND = 8000  # 8 kHz G.711: one byte per sample


def main(argv: list[str]) -> int:
    alaw = "--alaw" in argv
    config = aai.TTSConfig(
        voice_id="aai-kyla",
        language="english",
        encoding="pcm_alaw" if alaw else "pcm_mulaw",
        sample_rate=8000,
    )
    out_path = "reply.alaw" if alaw else "reply.ulaw"

    # One WebSocket session per call, one request per sentence
    with aai.TTSSession(config, api_key=os.environ["ASSEMBLYAI_API_KEY"]) as session:
        with open(out_path, "wb") as out:
            for sentence in REPLY:
                sent = time.perf_counter()
                first = None
                size = 0
                for chunk in session.speak(sentence):
                    if first is None:
                        first = time.perf_counter() - sent
                    size += len(chunk)
                    out.write(chunk)  # on a live call: pace to the carrier at 8,000 bytes/s
                first_ms = f"{first * 1000:.0f} ms" if first is not None else "no audio"
                print(f"first audio {first_ms:>8}  {size / BYTES_PER_SECOND:5.2f} s  {sentence}")

    print(f"wrote {out_path} (raw G.711, no header; play with: "
          f"ffplay -f {'alaw' if alaw else 'mulaw'} -ar 8000 {out_path})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
