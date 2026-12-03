"""Render a folder of cached IVR prompts to 8 kHz mu-law files over the HTTP API.

Each prompts/<name>.ssml (or .txt) file is converted to plain text with
ssml_to_text.convert(), synthesized with one HTTP request, and written to
out/<name>.ulaw as raw G.711 mu-law with no header, ready for a carrier.

Usage: python render_prompts.py [prompts_dir] [out_dir] [--alaw]
"""

import os
import sys
from pathlib import Path

import assemblyai as aai

from ssml_to_text import convert


def main(argv: list[str]) -> int:
    alaw = "--alaw" in argv
    args = [a for a in argv if a != "--alaw"]
    prompts_dir = Path(args[0] if args else "prompts")
    out_dir = Path(args[1] if len(args) > 1 else "out")
    out_dir.mkdir(parents=True, exist_ok=True)

    config = aai.TTSConfig(
        voice_id="aai-kyla",
        language="english",
        encoding="pcm_alaw" if alaw else "pcm_mulaw",
        sample_rate=8000,
        container=aai.TTSContainer.raw,  # raw G.711 bytes, no WAV header
    )
    tts = aai.TextToSpeech(api_key=os.environ["ASSEMBLYAI_API_KEY"])

    paths = sorted(p for p in prompts_dir.iterdir() if p.suffix in (".ssml", ".txt"))
    if not paths:
        print(f"no .ssml or .txt files in {prompts_dir}")
        return 1
    for path in paths:
        result = convert(path.read_text(encoding="utf-8"))
        response = tts.synthesize(result.text, config)
        target = out_dir / (path.stem + (".alaw" if alaw else ".ulaw"))
        target.write_bytes(response.audio)
        print(f"{path.name} -> {target} ({response.audio_duration_ms} ms, "
              f"{response.billed_characters} characters)")
        print(f"  text: {result.text}")
        for flag in result.flags:
            print(f"  check: {flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
