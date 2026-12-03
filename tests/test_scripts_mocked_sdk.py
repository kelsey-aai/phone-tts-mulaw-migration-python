"""Run the three scripts against a mocked AssemblyAI SDK: no API key, no network.

The fakes replace only TextToSpeech and TTSSession. TTSConfig and
TTSContainer are the real SDK classes, so a config the SDK would reject
still fails here.
"""

import runpy
import sys
from pathlib import Path

import assemblyai as aai
import pytest

ROOT = Path(__file__).resolve().parent.parent


class FakeResponse:
    def __init__(self, text, config):
        self.audio = b"\xff" * (8 * len(text))  # mu-law silence-ish bytes, 8 per char
        self.audio_duration_ms = len(text)
        self.billed_characters = len(text)
        self.voice_id = config.voice_id


class FakeTextToSpeech:
    calls = []

    def __init__(self, *, api_key=None, client=None, config=None):
        assert api_key == "test-key"

    def synthesize(self, text, config=None):
        FakeTextToSpeech.calls.append((text, config))
        return FakeResponse(text, config)


class FakeTTSSession:
    instances = []

    def __init__(self, config=None, *, api_key=None, **kwargs):
        assert api_key == "test-key"
        self.config = config
        self.spoken = []
        self.closed = False
        FakeTTSSession.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed = True

    def speak(self, text):
        self.spoken.append(text)
        yield b"\x7f" * 4000
        yield b"\x7f" * 4000


@pytest.fixture(autouse=True)
def fake_sdk(monkeypatch, tmp_path):
    FakeTextToSpeech.calls = []
    FakeTTSSession.instances = []
    monkeypatch.setenv("ASSEMBLYAI_API_KEY", "test-key")
    monkeypatch.setattr(aai, "TextToSpeech", FakeTextToSpeech)
    monkeypatch.setattr(aai, "TTSSession", FakeTTSSession)
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(ROOT))


def run(script, *args, monkeypatch):
    monkeypatch.setattr(sys, "argv", [script, *args])
    try:
        runpy.run_path(str(ROOT / script), run_name="__main__")
    except SystemExit as exit_:
        assert exit_.code in (0, None)


def test_quickstart_writes_raw_mulaw_from_one_session(monkeypatch):
    run("quickstart.py", monkeypatch=monkeypatch)
    (session,) = FakeTTSSession.instances
    assert session.config.encoding == "pcm_mulaw" and session.config.sample_rate == 8000
    assert session.config.voice_id == "aai-kyla" and session.config.language == "english"
    assert len(session.spoken) == 3 and session.closed
    assert Path("reply.ulaw").stat().st_size == 3 * 8000


def test_stream_reply_prints_time_to_first_audio(monkeypatch, capsys):
    run("stream_reply.py", monkeypatch=monkeypatch)
    out = capsys.readouterr().out
    assert out.count("first audio") == 3
    assert Path("reply.ulaw").stat().st_size == 3 * 8000
    run("stream_reply.py", "--alaw", monkeypatch=monkeypatch)
    assert FakeTTSSession.instances[-1].config.encoding == "pcm_alaw"


def test_render_prompts_converts_ssml_and_writes_ulaw(monkeypatch, capsys, tmp_path):
    run("render_prompts.py", str(ROOT / "prompts"), "out", monkeypatch=monkeypatch)
    texts = {t for t, _ in FakeTextToSpeech.calls}
    assert "Your order number is 4-8-1-7-2-9. The balance is $1,248.50." in texts
    assert all("<" not in t for t in texts)
    _, config = FakeTextToSpeech.calls[0]
    assert config.encoding == "pcm_mulaw" and config.sample_rate == 8000
    assert config.container == aai.TTSContainer.raw
    assert sorted(p.name for p in Path("out").iterdir()) == [
        "callback.ulaw", "hours.ulaw", "order_status.ulaw"]
    assert "check: <prosody>" in capsys.readouterr().out
