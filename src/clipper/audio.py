"""Narration providers for generated videos."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def synthesize_polly(
    text: str,
    audio_path: Path,
    timings_path: Path,
    *,
    voice: str = "Joanna",
    region: str = "eu-west-1",
    client: Any = None,
) -> list[dict[str, Any]]:
    """Create an MP3 and word timings with Amazon Polly."""
    text = text.strip()
    if not text:
        raise ValueError("narration text must not be empty")
    if client is None:
        import boto3

        client = boto3.client("polly", region_name=region)

    audio = client.synthesize_speech(OutputFormat="mp3", VoiceId=voice, TextType="text", Text=text)
    stream = audio.get("AudioStream")
    if stream is None:
        raise RuntimeError("Amazon Polly returned no audio stream")
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    audio_path.write_bytes(stream.read())

    marks_response = client.synthesize_speech(
        OutputFormat="json",
        VoiceId=voice,
        TextType="text",
        SpeechMarkTypes=["word"],
        Text=text,
    )
    marks_stream = marks_response.get("AudioStream")
    if marks_stream is None:
        raise RuntimeError("Amazon Polly returned no speech marks")
    words: list[dict[str, Any]] = []
    for line in marks_stream.read().decode("utf-8").splitlines():
        if not line.strip():
            continue
        mark = json.loads(line)
        if mark.get("type") == "word":
            words.append({"word": mark["value"], "startMs": int(mark["time"]), "endMs": None})
    for current, following in zip(words, words[1:]):
        current["endMs"] = max(current["startMs"] + 1, following["startMs"])
    if words:
        words[-1]["endMs"] = max(words[-1]["startMs"] + 1, int(audio.get("DurationMs", words[-1]["startMs"] + 1)))
    timings_path.parent.mkdir(parents=True, exist_ok=True)
    timings_path.write_text(json.dumps(words, ensure_ascii=False, indent=2))
    return words
