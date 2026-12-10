"""Exportação de itens para CSV, JSON, Markdown e PDF."""
from __future__ import annotations

import csv
import io
import json
import logging
from datetime import datetime
from pathlib import Path

logging.getLogger("fontTools").setLevel(logging.WARNING)  # evita logs ruidosos ao gerar PDF
FONT_DIR = Path(__file__).resolve().parent / "fonts"

FIELDS = ["title", "url", "source_name", "source_group", "category", "tags", "published", "author", "summary"]
LABELS = {
    "title": "Título",
    "url": "Link",
    "source_name": "Fonte",
    "source_group": "Grupo da fonte",
    "category": "Categoria",
    "tags": "Tags",
    "published": "Publicado em",
    "author": "Autor",
    "summary": "Resumo",
}


def _date(v: str | None) -> str:
    if not v:
        return ""
    try:
        return datetime.fromisoformat(v).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return v


def to_csv(items: list[dict]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([LABELS[f] for f in FIELDS])
    for it in items:
        row = []
        for f in FIELDS:
            v = it.get(f)
            if f == "tags":
                v = ", ".join(v or [])
            elif f == "published":
                v = _date(v or it.get("fetched_at"))
            row.append(v or "")
        w.writerow(row)
    return ("﻿" + buf.getvalue()).encode("utf-8")  # BOM para o Excel abrir acentos corretamente


def to_json(items: list[dict]) -> bytes:
    data = [{f: it.get(f) for f in FIELDS + ["fetched_at"]} for it in items]
    return json.dumps({"exported_at": datetime.now().isoformat(timespec="seconds"), "count": len(data), "items": data},
                      ensure_ascii=False, indent=2).encode("utf-8")


def _group(items: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for it in items:
        groups.setdefault(it.get("category") or "Sem categoria", []).append(it)
    return dict(sorted(groups.items(), key=lambda kv: -len(kv[1])))


def to_markdown(items: list[dict], digest: str | None = None, title: str = "Notícias de IA e Tecnologia") -> bytes:
    out = [f"# {title}", "", f"_Exportado em {datetime.now().strftime('%d/%m/%Y %H:%M')} · {len(items)} itens_", ""]
    if digest:
        out += ["## Resumo do período", "", digest.strip(), ""]
    for cat, its in _group(items).items():
        out += [f"## {cat} ({len(its)})", ""]
        for it in its:
            out.append(f"### [{it['title']}]({it['url']})")
            meta = f"*{it.get('source_name', '')}* · {_date(it.get('published') or it.get('fetched_at'))}"
            out.append(meta)
            if it.get("summary"):
                out += ["", it["summary"]]
            out.append("")
    return "\n".join(out).encode("utf-8")


def to_pdf(items: list[dict], digest: str | None = None, title: str = "Notícias de IA e Tecnologia") -> bytes:
    from fpdf import FPDF

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_font("DejaVu", "", str(FONT_DIR / "DejaVuSans.ttf"))
    pdf.add_font("DejaVu", "B", str(FONT_DIR / "DejaVuSans-Bold.ttf"))
    pdf.add_page()
    w = pdf.w - pdf.l_margin - pdf.r_margin

    pdf.set_font("DejaVu", "B", 18)
    pdf.multi_cell(w, 9, title)
    pdf.set_font("DejaVu", "", 9)
    pdf.set_text_color(110, 110, 110)
    pdf.multi_cell(w, 5, f"Exportado em {datetime.now().strftime('%d/%m/%Y %H:%M')} · {len(items)} itens")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(3)

    if digest:
        pdf.set_font("DejaVu", "B", 13)
        pdf.multi_cell(w, 7, "Resumo do período")
        pdf.set_font("DejaVu", "", 9.5)
        for line in digest.strip().splitlines():
            line = line.strip()
            if not line:
                pdf.ln(2)
                continue
            if line.startswith("#"):
                pdf.set_font("DejaVu", "B", 11)
                pdf.multi_cell(w, 6, line.lstrip("# ").strip())
                pdf.set_font("DejaVu", "", 9.5)
            else:
                pdf.multi_cell(w, 5, line.replace("**", "").replace("_", ""))
        pdf.ln(4)

    for cat, its in _group(items).items():
        pdf.set_font("DejaVu", "B", 13)
        pdf.set_fill_color(235, 240, 250)
        pdf.multi_cell(w, 8, f"{cat} ({len(its)})", fill=True)
        pdf.ln(1)
        for it in its:
            pdf.set_font("DejaVu", "B", 10.5)
            pdf.set_text_color(20, 60, 150)
            pdf.multi_cell(w, 5.5, it["title"], link=it["url"])
            pdf.set_text_color(110, 110, 110)
            pdf.set_font("DejaVu", "", 8.5)
            pdf.multi_cell(w, 4.5, f"{it.get('source_name', '')} · {_date(it.get('published') or it.get('fetched_at'))}")
            pdf.set_text_color(0, 0, 0)
            if it.get("summary"):
                pdf.set_font("DejaVu", "", 9.5)
                pdf.multi_cell(w, 5, it["summary"])
            pdf.ln(2.5)
    return bytes(pdf.output())


EXPORTERS = {
    "csv": (to_csv, "text/csv; charset=utf-8"),
    "json": (to_json, "application/json"),
    "md": (to_markdown, "text/markdown; charset=utf-8"),
    "pdf": (to_pdf, "application/pdf"),
}
