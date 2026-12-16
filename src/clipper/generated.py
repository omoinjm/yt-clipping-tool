"""Structured contracts and providers for prompt-driven generated videos."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from .config import settings

TEMPLATES = ("kinetic", "collage", "data-card", "sketch")
MAX_SCENES = 12

STORYBOARD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "maxLength": 120},
        "description": {"type": "string", "maxLength": 2000},
        "template": {"type": "string", "enum": list(TEMPLATES)},
        "duration_seconds": {"type": "number", "minimum": 10, "maximum": 90},
        "narration": {"type": "string", "maxLength": 6000},
        "scenes": {
            "type": "array",
            "minItems": 1,
            "maxItems": MAX_SCENES,
            "items": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": ["text", "image", "quote", "data"]},
                    "start": {"type": "number", "minimum": 0},
                    "end": {"type": "number", "exclusiveMinimum": 0},
                    "text": {"type": "string", "maxLength": 500},
                    "caption": {"type": "string", "maxLength": 500},
                    "image_asset": {"type": ["string", "null"]},
                    "label": {"type": "string", "maxLength": 100},
                    "value": {"type": "string", "maxLength": 100},
                },
                "required": ["kind", "start", "end", "text", "caption", "image_asset", "label", "value"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["title", "description", "template", "duration_seconds", "narration", "scenes"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """\
You are a short-form motion-graphics director. Turn a user's brief into a
self-contained vertical 9:16 explainer video plan. Prefer clear visual
storytelling over AI decoration. Use only the requested templates and keep
scene text concise enough to read on a phone. Scene times must be increasing,
non-overlapping, and fit within duration_seconds. Use image_asset only for
assets explicitly listed by the user; otherwise use null. Return only the
requested JSON schema.
"""


@dataclass(frozen=True)
class GeneratedScene:
    kind: str
    start: float
    end: float
    text: str
    caption: str
    image_asset: str | None = None
    label: str = ""
    value: str = ""


@dataclass(frozen=True)
class GeneratedVideoSpec:
    title: str
    description: str
    template: str
    duration_seconds: float
    narration: str
    scenes: tuple[GeneratedScene, ...]
    version: int = 1

    def as_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "title": self.title,
            "description": self.description,
            "template": self.template,
            "duration_seconds": self.duration_seconds,
            "narration": self.narration,
            "scenes": [
                {
                    "kind": s.kind,
                    "start": s.start,
                    "end": s.end,
                    "text": s.text,
                    "caption": s.caption,
                    "image_asset": s.image_asset,
                    "label": s.label,
                    "value": s.value,
                }
                for s in self.scenes
            ],
        }


def _clean_text(value: Any, field: str, limit: int) -> str:
    text = str(value or "").strip()
    if not text:
        raise ValueError(f"{field} must not be empty")
    if len(text) > limit:
        raise ValueError(f"{field} exceeds {limit} characters")
    return text


def validate_spec(raw: dict[str, Any], allowed_assets: set[str] | None = None) -> GeneratedVideoSpec:
    """Validate and normalize model output before it reaches the renderer."""
    if not isinstance(raw, dict):
        raise ValueError("storyboard must be an object")
    template = raw.get("template")
    if template not in TEMPLATES:
        raise ValueError(f"template must be one of {', '.join(TEMPLATES)}")
    duration = float(raw.get("duration_seconds", 0))
    if not 10 <= duration <= 90:
        raise ValueError("duration_seconds must be between 10 and 90")
    raw_scenes = raw.get("scenes")
    if not isinstance(raw_scenes, list) or not raw_scenes or len(raw_scenes) > MAX_SCENES:
        raise ValueError(f"scenes must contain 1-{MAX_SCENES} items")

    scenes: list[GeneratedScene] = []
    previous_end = 0.0
    for i, item in enumerate(raw_scenes, 1):
        if not isinstance(item, dict):
            raise ValueError(f"scene {i} must be an object")
        kind = item.get("kind")
        if kind not in {"text", "image", "quote", "data"}:
            raise ValueError(f"scene {i} has an invalid kind")
        start, end = float(item.get("start", -1)), float(item.get("end", -1))
        if start < previous_end or end <= start or end > duration:
            raise ValueError(f"scene {i} timings must be increasing and fit the duration")
        image_asset = item.get("image_asset")
        if image_asset is not None:
            image_asset = _clean_text(image_asset, f"scene {i} image_asset", 200)
            if (
                not re.fullmatch(r"[a-zA-Z0-9._/-]+", image_asset)
                or image_asset.startswith("/")
                or any(part in {"", ".", ".."} for part in image_asset.split("/"))
            ):
                raise ValueError(f"scene {i} image_asset contains invalid characters")
            if allowed_assets is not None and image_asset not in allowed_assets:
                raise ValueError(f"scene {i} references an unavailable image asset")
        scenes.append(
            GeneratedScene(
                kind=kind,
                start=start,
                end=end,
                text=_clean_text(item.get("text"), f"scene {i} text", 500),
                caption=_clean_text(item.get("caption"), f"scene {i} caption", 500),
                image_asset=image_asset,
                label=str(item.get("label") or "")[:100],
                value=str(item.get("value") or "")[:100],
            )
        )
        previous_end = end

    return GeneratedVideoSpec(
        title=_clean_text(raw.get("title"), "title", 120),
        description=_clean_text(raw.get("description"), "description", 2000),
        template=template,
        duration_seconds=duration,
        narration=_clean_text(raw.get("narration"), "narration", 6000),
        scenes=tuple(scenes),
    )


def _create(system: str, user: str):
    import anthropic

    request = dict(
        model=settings.anthropic_model,
        max_tokens=12000,
        system=system,
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": STORYBOARD_SCHEMA}},
        messages=[{"role": "user", "content": user}],
    )
    if settings.claude_provider == "bedrock":
        return anthropic.AnthropicBedrock(aws_region=settings.aws_region).messages.create(**request)
    return anthropic.Anthropic().beta.messages.create(
        **request, betas=["server-side-fallback-2026-07-01"], fallbacks="default"
    )


def generate_storyboard(
    brief: str,
    duration_seconds: int = 45,
    assets: list[str] | None = None,
    context: str | None = None,
) -> GeneratedVideoSpec:
    """Generate a validated storyboard from a user brief using the configured Claude provider."""
    brief = brief.strip()
    if not brief:
        raise ValueError("brief must not be empty")
    if not 10 <= duration_seconds <= 90:
        raise ValueError("duration_seconds must be between 10 and 90")
    asset_text = ", ".join(assets or []) or "none"
    context_text = f"<prior conversation>\n{context}\n</prior conversation>\n" if context else ""
    response = _create(
        SYSTEM_PROMPT,
        f"Create a {duration_seconds}-second vertical video.\n"
        f"Allowed uploaded assets: {asset_text}\n"
        f"{context_text}\n"
        f"<brief>\n{brief}\n</brief>",
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined storyboard generation: {response.stop_details}")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Claude storyboard response was truncated")
    text = next((b.text for b in response.content if b.type == "text"), None)
    if not text:
        raise RuntimeError("Claude returned no storyboard")
    try:
        return validate_spec(json.loads(text), set(assets or []))
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise RuntimeError(f"Claude returned an invalid storyboard: {exc}") from exc
