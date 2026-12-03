"""Convert Amazon Polly / Google Cloud TTS SSML prompts to plain text for AssemblyAI TTS.

AssemblyAI TTS has no SSML support and no pronunciation dictionary. The
prompting guide (https://www.assemblyai.com/docs/tts/prompting-guide) maps
most of what SSML did onto punctuation, capitals and dashes:

    <say-as interpret-as="digits|characters">  -> dashes between digits/letters
    <say-as interpret-as="telephone|currency|date|...">  -> the text as written
    <break>                                    -> a comma, or an ellipsis for a long break
    <emphasis>                                 -> the word in capitals
    <sub alias="...">                          -> the alias
    <p>, <s>                                   -> sentence and paragraph breaks
    <prosody>, <phoneme>, vendor tags          -> text kept, tag flagged (no equivalent)

Square-bracket tags such as [pause] are read aloud as words, so they are
stripped and flagged.

Usage: python ssml_to_text.py prompts/*.ssml
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

SPELL_OUT = {"digits", "characters", "spell-out", "verbatim"}
NO_EQUIVALENT = {"prosody", "phoneme", "lexicon", "audio", "voice", "lang"}
DROP_SILENTLY = {"speak", "mark", "desc"}
LONG_BREAK_STRENGTHS = {"strong", "x-strong"}
LONG_BREAK_MS = 1000


@dataclass
class Converted:
    text: str
    flags: list[str] = field(default_factory=list)  # tags with no plain-text equivalent


def _break_ms(time_value: str) -> float:
    m = re.fullmatch(r"\s*([\d.]+)\s*(ms|s)\s*", time_value or "")
    if not m:
        return 0.0
    value = float(m.group(1))
    return value * 1000 if m.group(2) == "s" else value


def _spell(text: str) -> str:
    chars = [c.upper() if c.isalpha() else c for c in text if c.isalnum()]
    return "-".join(chars)


class _Converter(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.flags: list[str] = []
        # Each open tag: (name, attrs, index in self.out where its content starts)
        self.stack: list[tuple[str, dict, int]] = []

    def _flag(self, message: str) -> None:
        if message not in self.flags:
            self.flags.append(message)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "break":
            self._add_break(attrs)
            return
        if tag in ("p", "s"):
            self._end_sentence()
        if tag == "phoneme":
            self._flag(f"<phoneme ph=\"{attrs.get('ph', '')}\">: no equivalent; rewrite the "
                       "word or spell it with dashes")
        elif tag in NO_EQUIVALENT:
            self._flag(f"<{tag}>: no equivalent; text kept as written")
        elif ":" in tag:
            self._flag(f"<{tag}>: vendor-specific tag; text kept as written")
        elif tag not in DROP_SILENTLY | {"say-as", "emphasis", "sub", "p", "s"}:
            self._flag(f"<{tag}>: unknown tag; text kept as written")
        self.stack.append((tag, attrs, len(self.out)))

    def handle_startendtag(self, tag, attrs):
        if tag == "break":
            self._add_break(dict(attrs))
        elif tag not in DROP_SILENTLY:
            self.handle_starttag(tag, attrs)
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1][0] != tag:
            return  # malformed or unmatched: ignore
        name, attrs, start = self.stack.pop()
        inner = "".join(self.out[start:])
        if name == "say-as" and attrs.get("interpret-as", "").lower() in SPELL_OUT:
            inner = _spell(inner)
        elif name == "emphasis" and attrs.get("level", "moderate") != "reduced":
            inner = inner.upper()
        elif name == "sub":
            inner = attrs.get("alias", inner)
        del self.out[start:]
        self.out.append(inner)
        if name in ("p", "s"):
            self._end_sentence()

    def handle_data(self, data):
        self.out.append(data)

    def _add_break(self, attrs: dict) -> None:
        long = (attrs.get("strength", "").lower() in LONG_BREAK_STRENGTHS
                or _break_ms(attrs.get("time", "")) >= LONG_BREAK_MS)
        before = "".join(self.out).rstrip()
        if not before or before[-1] in ".!?,;:":
            self.out.append(" ")  # punctuation already gives the pause
        else:
            self.out.append("... " if long else ", ")

    def _end_sentence(self) -> None:
        before = "".join(self.out).rstrip()
        if before and before[-1] not in ".!?":
            self.out.append(".")
        self.out.append(" ")


def convert(ssml: str) -> Converted:
    """Return the plain text for one SSML prompt, plus flags for what didn't carry over."""
    parser = _Converter()
    parser.feed(ssml)
    parser.close()
    text = "".join(parser.out)
    brackets = re.findall(r"\[[^\]]*\]", text)
    for tag in dict.fromkeys(brackets):
        parser._flag(f"{tag}: square-bracket tags are read aloud; removed")
    text = re.sub(r"\[[^\]]*\]", " ", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([,.!?;:])", r"\1", text)
    return Converted(text=text.strip(), flags=parser.flags)


def main(paths: list[str]) -> int:
    if not paths:
        print(__doc__.strip().splitlines()[-1])
        return 2
    for path in paths:
        result = convert(Path(path).read_text(encoding="utf-8"))
        print(f"{path}\n  text: {result.text}")
        for flag in result.flags:
            print(f"  flag: {flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
