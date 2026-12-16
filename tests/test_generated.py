import pytest

from clipper.generated import validate_spec


def spec(**overrides):
    value = {
        "title": "Why sleep matters",
        "description": "A concise explainer.",
        "template": "kinetic",
        "duration_seconds": 20,
        "narration": "Sleep helps your body recover.",
        "scenes": [
            {
                "kind": "text",
                "start": 0,
                "end": 10,
                "text": "Sleep is not wasted time",
                "caption": "Sleep is not wasted time",
                "image_asset": None,
                "label": "",
                "value": "",
            },
            {
                "kind": "data",
                "start": 10,
                "end": 20,
                "text": "Recovery starts at night",
                "caption": "Recovery starts at night",
                "image_asset": None,
                "label": "Recovery",
                "value": "100%",
            },
        ],
    }
    value.update(overrides)
    return value


def test_validate_spec_normalizes_scene_contract():
    result = validate_spec(spec())
    assert result.template == "kinetic"
    assert result.scenes[1].value == "100%"


@pytest.mark.parametrize(
    "change, message",
    [
        ({"template": "unknown"}, "template"),
        ({"duration_seconds": 9}, "duration"),
        ({"scenes": []}, "scenes"),
    ],
)
def test_validate_spec_rejects_invalid_top_level_values(change, message):
    with pytest.raises(ValueError, match=message):
        validate_spec(spec(**change))


def test_validate_spec_rejects_overlapping_scenes():
    scenes = spec()["scenes"]
    scenes[1]["start"] = 9
    with pytest.raises(ValueError, match="timings"):
        validate_spec(spec(scenes=scenes))


def test_validate_spec_rejects_unsafe_asset_path():
    scenes = spec()["scenes"]
    scenes[0]["image_asset"] = "../secret.png"
    with pytest.raises(ValueError, match="image_asset"):
        validate_spec(spec(scenes=scenes))


def test_validate_spec_rejects_unavailable_asset():
    scenes = spec()["scenes"]
    scenes[0]["image_asset"] = "reference.png"
    with pytest.raises(ValueError, match="unavailable"):
        validate_spec(spec(scenes=scenes), allowed_assets={"other.png"})
