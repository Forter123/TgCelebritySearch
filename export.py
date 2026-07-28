import json
import re
from io import BytesIO

from openpyxl import Workbook

COLUMNS = [
    ("name_en", "Name (EN)"),
    ("language", "Language"),
    ("role", "Role"),
    ("category", "Category"),
    ("trust", "Trust"),
    ("why_fits", "Why fits"),
    ("funnel_role", "Funnel role"),
    ("best_format", "Best format"),
    ("media", "Media"),
    ("link", "Link"),
    ("risk", "Risk"),
    ("risk_reason", "Risk reason"),
    ("score", "Score"),
    ("recent_hooks", "Recent hooks"),
]


def parse_candidates_json(raw_text: str) -> dict:
    text = raw_text.strip()
    text = re.sub(r"^```(?:json)?", "", text)
    text = re.sub(r"```$", "", text.strip())
    return json.loads(text.strip())


def build_excel(data: dict) -> BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "Candidates"
    ws.append([label for _, label in COLUMNS] + ["Angles"])
    for c in data.get("candidates", []):
        row = [c.get(key, "") for key, _ in COLUMNS]
        angles = c.get("angles", [])
        row.append(" | ".join(angles) if isinstance(angles, list) else angles)
        ws.append(row)
    ws.column_dimensions["A"].width = 30

    ws2 = wb.create_sheet("Summary")
    ws2.append(["TOP-5", ", ".join(data.get("top5", []))])
    ws2.append(["TOP-5 reasoning", data.get("top5_reasoning", "")])
    ws2.append(["News-style", ", ".join(data.get("classification", {}).get("news_style", []))])
    ws2.append(["Interview", ", ".join(data.get("classification", {}).get("interview", []))])
    ws2.append(["Expert", ", ".join(data.get("classification", {}).get("expert", []))])
    ws2.append(["Quick takeaway", data.get("quick_takeaway", "")])

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def format_candidate_card(c: dict) -> str:
    return (
        f"<b>{c.get('name_en', '?')}</b> ({c.get('name_local', '')})\n"
        f"Роль: {c.get('role', '-')}\n"
        f"Доверие: {c.get('trust', '-')} | Score: {c.get('score', '-')} | Риск: {c.get('risk', '-')}\n"
        f"Ссылка: {c.get('link', '-')}\n"
        f"Почему подходит: {c.get('why_fits', '-')}"
    )


def format_summary(data: dict) -> str:
    cl = data.get("classification", {})
    return (
        f"<b>ТОП-5:</b> {', '.join(data.get('top5', []))}\n"
        f"{data.get('top5_reasoning', '')}\n\n"
        f"<b>News-style:</b> {', '.join(cl.get('news_style', []))}\n"
        f"<b>Interview:</b> {', '.join(cl.get('interview', []))}\n"
        f"<b>Expert:</b> {', '.join(cl.get('expert', []))}\n\n"
        f"<b>Быстрый вывод:</b>\n{data.get('quick_takeaway', '')}"
    )
