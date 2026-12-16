import io
import json

from clipper.audio import synthesize_polly


class FakePolly:
    def __init__(self):
        self.calls = []

    def synthesize_speech(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs["OutputFormat"] == "mp3":
            return {"AudioStream": io.BytesIO(b"audio"), "DurationMs": 900}
        marks = b'{"type":"word","time":100,"value":"Hello"}\n{"type":"word","time":500,"value":"world"}\n'
        return {"AudioStream": io.BytesIO(marks)}


def test_synthesize_polly_writes_audio_and_word_timings(tmp_path):
    words = synthesize_polly("Hello world", tmp_path / "voice.mp3", tmp_path / "words.json", client=FakePolly())
    assert (tmp_path / "voice.mp3").read_bytes() == b"audio"
    assert json.loads((tmp_path / "words.json").read_text()) == [
        {"word": "Hello", "startMs": 100, "endMs": 500},
        {"word": "world", "startMs": 500, "endMs": 900},
    ]
