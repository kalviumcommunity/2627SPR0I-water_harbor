from pathlib import Path

import pytest

from app.cli.seed_campus_locations import parse_water_points_doc


REAL_DOC = Path(__file__).resolve().parents[3] / "docs" / "water_points.md"


def test_parse_real_water_points_doc():
    parsed = parse_water_points_doc(REAL_DOC.read_text(encoding="utf-8"))
    assert len(parsed.blocks) == 6
    assert sum(len(block.floors) for block in parsed.blocks) == 12
    assert len(parsed.facilities) == 5
    assert parsed.water_points == []


def test_malformed_academic_block_row_raises():
    text = REAL_DOC.read_text(encoding="utf-8").replace(
        "| **Block 6** | `BLK-6` | Floor 1, Floor 2 |",
        "| **Block 6** | missing-code | Floor 1, Floor 2 |",
    )
    with pytest.raises(ValueError, match="Malformed Academic Blocks row"):
        parse_water_points_doc(text)


def test_optional_water_point_table_is_parsed():
    original = REAL_DOC.read_text(encoding="utf-8")
    text = original.split("## Water Points", 1)[0] + """
## Water Points
| Name | Location detail | Place | Type |
| :--- | :--- | :--- | :--- |
| North Cooler | Near lab | BLK-1 > Floor 1 | water_cooler |
"""
    parsed = parse_water_points_doc(text)
    assert len(parsed.water_points) == 1
    assert parsed.water_points[0].place == "BLK-1 > Floor 1"


def test_html_comment_water_point_row_is_ignored():
    parsed = parse_water_points_doc(REAL_DOC.read_text(encoding="utf-8"))
    assert parsed.water_points == []
