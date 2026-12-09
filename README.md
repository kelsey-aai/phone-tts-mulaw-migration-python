# Move Polly or Google Cloud TTS phone prompts to 8 kHz mu-law with AssemblyAI

Companion code for the AssemblyAI guide [Google Cloud TTS and Amazon Polly alternatives for AI phone agents](https://www.assemblyai.com/blog/google-cloud-tts-amazon-polly-alternatives-phone-agents).

Everything here produces raw 8 kHz G.711 mu-law (or A-law with `--alaw`) with no WAV header, which is what a carrier media stream such as Twilio's expects. It uses AssemblyAI-TTS-1.1 (`assemblyai-tts-1-1`) with the docs' default English voice, `aai-kyla`.

## Quick start

```bash
git clone https://github.com/kelsey-aai/phone-tts-mulaw-migration-python.git
cd phone-tts-mulaw-migration-python
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env               # add your ASSEMBLYAI_API_KEY
set -a && source .env && set +a    # the scripts read the key from the environment
```

Then:

```bash
python ssml_to_text.py prompts/*.ssml   # see what your SSML becomes (no API key needed)
python render_prompts.py prompts out    # render each prompt to out/<name>.ulaw over the HTTP API
python quickstart.py                    # the snippet from the post: one WebSocket session, reply.ulaw
python stream_reply.py                  # the same, printing time to first audio per sentence
```

Play a raw file with `ffplay -f mulaw -ar 8000 reply.ulaw`. Python's `wave` module can't open G.711.

## Files

| File | What it does |
|---|---|
| `ssml_to_text.py` | Converts Polly / Google SSML to plain text and flags the tags with no equivalent |
| `render_prompts.py` | Renders a folder of cached IVR prompts (`.ssml` or `.txt`) to `.ulaw` files, one HTTP request each |
| `quickstart.py` | The code sample from the post, unchanged |
| `stream_reply.py` | The same session, with time to first audio per sentence and an `--alaw` switch |
| `prompts/` | Three sample SSML prompts |
| `tests/` | Converter tests, and the three scripts run against a mocked SDK |

## How the converter maps SSML

From the [AssemblyAI TTS prompting guide](https://www.assemblyai.com/docs/tts/prompting-guide). AssemblyAI TTS has no SSML support and no pronunciation dictionary.

| SSML | Plain text |
|---|---|
| `<say-as interpret-as="digits">` or `"characters"` | Dashes between digits or letters: `4-3-2-1`, `K-7-Q-2` |
| `<say-as interpret-as="telephone">`, `"currency"`, `"date"` | Written as-is; the server normalizes it |
| `<break>` | A comma, or an ellipsis for a break of 1 s or more (or `strong`/`x-strong`) |
| `<emphasis>` | The word in capitals |
| `<sub alias="...">` | The alias |
| `<p>`, `<s>` | Sentence breaks |
| `<prosody>`, `<phoneme>`, vendor tags such as `<amazon:effect>` | Text kept, tag flagged: no equivalent, so rewrite the line |
| `[pause]` and other square-bracket tags | Removed and flagged, because they're read aloud |

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

No API key needed. The SDK tests swap `TextToSpeech` and `TTSSession` for fakes and keep the real `TTSConfig`, so a config the SDK would reject still fails. They don't exercise the live API: run `python stream_reply.py` with a real key before you rely on it.

## On a live call

- Pace the bytes to the carrier at the wire rate, 8,000 bytes per second for 8 kHz G.711.
- Keep one `TTSSession` open for the whole call. A connection per sentence pays the handshake each time and counts against your account's new-sessions-per-minute limit.
- Avoid MP3 for live audio: the encoder puts about 138 ms of silence before the speech at 8 kHz.

## Docs

- [TTS WebSocket API basics (audio formats)](https://www.assemblyai.com/docs/tts/connect-parameters)
- [TTS HTTP API](https://www.assemblyai.com/docs/tts/api-reference/http-api/overview)
- [TTS prompting guide](https://www.assemblyai.com/docs/tts/prompting-guide)
- [TTS voices](https://www.assemblyai.com/docs/tts/voices)
- [Twilio phone agent with AssemblyAI](https://www.assemblyai.com/blog/twilio-phone-agent-with-assemblyai)
