"""Hand a clip + word timings to the Remotion project and render the final Short."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from . import ffmpeg
from .config import settings


def to_captions(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """WhisperX words → @remotion/captions `Caption` objects (leading space = word boundary)."""
    out = []
    for w in words:
        text = w["word"].strip()
        if not text:
            continue
        start_ms = int(w["start"] * 1000)
        out.append({
            "text": " " + text,
            "startMs": start_ms,
            "endMs": max(start_ms + 1, int(w["end"] * 1000)),
            "timestampMs": start_ms,
            "confidence": w.get("score"),
        })
    return out


def render(clip_id: str, video: Path, words: list[dict[str, Any]], hook: str, out: Path,
           header: dict[str, Any] | None = None) -> None:
    """Render the final Short. `header` is a HeaderStyle (apps/remotion/src/header.ts); None = default preset."""
    rdir = settings.remotion_dir
    if not (rdir / "node_modules").exists():
        raise RuntimeError(f"run `npm install` in {rdir} first")

    public_clip = rdir / "public" / "clips" / f"{clip_id}.mp4"
    public_clip.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(video, public_clip)

    props = {
        "src": f"clips/{clip_id}.mp4",
        "durationSec": ffmpeg.duration(video),
        "hook": hook,
        "captions": to_captions(words),
    }
    if header:
        props["header"] = header
    props_path = out.with_suffix(".props.json")
    props_path.write_text(json.dumps(props, ensure_ascii=False))

    try:
        # Two attempts: Google Fonts loading occasionally times out inside the headless browser.
        for attempt in (1, 2):
            proc = _remotion(rdir, out, props_path)
            if proc.returncode == 0 or attempt == 2:
                break
        if proc.returncode != 0:
            raise RuntimeError(f"remotion render failed:\n{(proc.stderr or proc.stdout)[-3000:]}")
    finally:
        public_clip.unlink(missing_ok=True)


def _remotion(rdir: Path, out: Path, props_path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
            [
                "npx", "remotion", "render", "src/index.ts", "ShortClip", str(out.resolve()),
                f"--props={props_path.resolve()}", "--codec=h264", "--crf=18",
                f"--concurrency={os.environ.get('REMOTION_CONCURRENCY') or max(2, (os.cpu_count() or 4) - 2)}",
            ],
            cwd=rdir, capture_output=True, text=True,
        )


def render_generated(
    video_id: str,
    spec: dict[str, Any],
    audio: Path,
    words: list[dict[str, Any]],
    out: Path,
    assets: dict[str, Path] | None = None,
) -> None:
    """Render a validated generated-video scene spec with the Remotion composition."""
    rdir = settings.remotion_dir
    if not (rdir / "node_modules").exists():
            raise RuntimeError(f"run `npm install` in {rdir} first")
    public = rdir / "public"
    public_audio = public / "audio" / f"{video_id}.mp3"
    public_audio.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(audio, public_audio)
    asset_map: dict[str, str] = {}
    for name, source in (assets or {}).items():
        target = public / "assets" / f"{video_id}-{Path(name).name}"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        asset_map[name] = f"assets/{target.name}"
    props = {
            "videoId": video_id,
            "durationSec": spec["duration_seconds"],
            "template": spec["template"],
            "scenes": [
                {
                    "kind": s["kind"],
                    "start": s["start"],
                    "end": s["end"],
                    "text": s["text"],
                    "caption": s["caption"],
                    "imageAsset": s.get("image_asset"),
                    "label": s.get("label", ""),
                    "value": s.get("value", ""),
                }
                for s in spec["scenes"]
            ],
            "narrationWords": words,
            "audioSrc": f"audio/{video_id}.mp3",
            "assets": asset_map,
    }
    props_path = out.with_suffix(".props.json")
    props_path.write_text(json.dumps(props, ensure_ascii=False))
    try:
            proc = subprocess.run(
                [
                    "npx", "remotion", "render", "src/index.ts", "GeneratedVideo", str(out.resolve()),
                    f"--props={props_path.resolve()}", "--codec=h264", "--crf=18",
                    f"--concurrency={os.environ.get('REMOTION_CONCURRENCY') or max(2, (os.cpu_count() or 4) - 2)}",
                ],
                cwd=rdir, capture_output=True, text=True,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"generated Remotion render failed:\n{(proc.stderr or proc.stdout)[-3000:]}")
    finally:
            public_audio.unlink(missing_ok=True)
            for path in (public / "assets").glob(f"{video_id}-*"):
                path.unlink(missing_ok=True)
