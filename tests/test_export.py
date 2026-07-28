import json

import pytest
from openpyxl import load_workbook

from export import build_excel, format_candidate_card, format_summary, parse_candidates_json

SAMPLE_DATA = {
    "candidates": [
        {
            "name_local": "Иван Иванов",
            "name_en": "Ivan Ivanov",
            "role": "TV host",
            "category": "TV",
            "trust": "high",
            "why_fits": "Trusted by 25+",
            "funnel_role": "expert",
            "best_format": "interview",
            "media": "TV, YouTube",
            "link": "https://example.com/ivan",
            "risk": "low",
            "risk_reason": "no scandals",
            "score": 9,
            "recent_hooks": "recent interview about crypto",
            "angles": ["angle one", "angle two"],
        }
    ],
    "top5": ["Ivan Ivanov"],
    "top5_reasoning": "Best trust score",
    "classification": {
        "news_style": ["Ivan Ivanov"],
        "interview": [],
        "expert": [],
    },
    "quick_takeaway": "Test Ivan first",
}


def test_parse_candidates_json_plain():
    raw = json.dumps(SAMPLE_DATA)
    parsed = parse_candidates_json(raw)
    assert parsed["top5"] == ["Ivan Ivanov"]


def test_parse_candidates_json_fenced():
    raw = "```json\n" + json.dumps(SAMPLE_DATA) + "\n```"
    parsed = parse_candidates_json(raw)
    assert parsed["candidates"][0]["name_en"] == "Ivan Ivanov"


def test_parse_candidates_json_fenced_no_lang():
    raw = "```\n" + json.dumps(SAMPLE_DATA) + "\n```"
    parsed = parse_candidates_json(raw)
    assert parsed["quick_takeaway"] == "Test Ivan first"


def test_parse_candidates_json_invalid_raises():
    with pytest.raises(json.JSONDecodeError):
        parse_candidates_json("not json at all")


def test_build_excel_headers_and_rows():
    buf = build_excel(SAMPLE_DATA)
    wb = load_workbook(buf)
    ws = wb["Candidates"]
    header = [cell.value for cell in next(ws.iter_rows(min_row=1, max_row=1))]
    assert header[-1] == "Angles"
    assert "Name (EN)" in header

    row = [cell.value for cell in next(ws.iter_rows(min_row=2, max_row=2))]
    assert "Ivan Ivanov" in row
    assert "angle one | angle two" in row

    ws2 = wb["Summary"]
    summary_values = [cell.value for row in ws2.iter_rows() for cell in row]
    assert "Ivan Ivanov" in summary_values
    assert "Test Ivan first" in summary_values


def test_build_excel_handles_missing_fields():
    minimal = {"candidates": [{"name_en": "X"}]}
    buf = build_excel(minimal)
    wb = load_workbook(buf)
    ws = wb["Candidates"]
    row = [cell.value for cell in next(ws.iter_rows(min_row=2, max_row=2))]
    assert "X" in row


def test_format_summary_contains_key_fields():
    text = format_summary(SAMPLE_DATA)
    assert "Ivan Ivanov" in text
    assert "Test Ivan first" in text
    assert "<b>ТОП-5:</b>" in text


def test_format_candidate_card_handles_missing_keys():
    card = format_candidate_card({})
    assert "?" in card
    assert "Роль:" in card
