"""The English translation must match strings.json."""

import json
from pathlib import Path

COMPONENT = Path(__file__).parent.parent / "custom_components" / "firefly_cloud"


def test_en_translation_matches_strings():
    """translations/en.json is what Home Assistant shows, so it must carry everything in strings.json."""
    strings = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
    english = json.loads((COMPONENT / "translations" / "en.json").read_text(encoding="utf-8"))

    assert english == strings
