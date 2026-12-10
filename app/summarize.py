"""Resumos: extrativos (padrão, gratuitos) ou gerados pelo Claude (opcional, com chave da API)."""
from __future__ import annotations

import html
import json
import logging
import re
import urllib.request

log = logging.getLogger(__name__)

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"


def clean_html(raw: str | None) -> str:
    if not raw:
        return ""
    try:
        from bs4 import BeautifulSoup

        text = BeautifulSoup(raw, "html.parser").get_text(" ")
    except Exception:  # pragma: no cover
        text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def extractive_summary(text: str, max_chars: int = 420) -> str:
    """Pega as primeiras frases relevantes do texto, até max_chars."""
    text = clean_html(text)
    if not text:
        return ""
    # remove ruídos comuns de feeds
    text = re.sub(r"(The post .* appeared first on .*$)|(Continue reading.*$)|(Read more.*$)", "", text, flags=re.I).strip()
    text = re.sub(r"^arXiv:\S+\s+Announce Type:\s*\w+\s*Abstract:\s*", "", text)
    sentences = re.split(r"(?<=[.!?])\s+", text)
    out = ""
    for s in sentences:
        if len(s) < 25 and out:
            continue
        if len(out) + len(s) + 1 > max_chars:
            if not out:
                out = s[: max_chars - 1].rstrip() + "…"
            break
        out = f"{out} {s}".strip()
    return out


def _call_claude(api_key: str, model: str, prompt: str, max_tokens: int = 1024) -> str:
    body = json.dumps(
        {
            "model": model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
    ).encode()
    req = urllib.request.Request(
        ANTHROPIC_URL,
        data=body,
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read())
    return "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text").strip()


def ai_summary(api_key: str, model: str, title: str, content: str) -> str:
    prompt = (
        "Resuma a notícia abaixo em português do Brasil, em 2 a 3 frases objetivas, destacando o que é novo "
        "e por que importa para quem acompanha IA e tecnologia. Responda só com o resumo.\n\n"
        f"Título: {title}\n\nTexto:\n{clean_html(content)[:6000]}"
    )
    return _call_claude(api_key, model, prompt, max_tokens=400)


def ai_digest(api_key: str, model: str, items: list[dict]) -> str:
    """Gera um briefing em Markdown a partir de uma lista de itens."""
    lines = []
    for i, it in enumerate(items[:120], 1):
        lines.append(f"{i}. [{it.get('category')}] {it.get('title')} ({it.get('source_name')}) - {it.get('summary') or ''}"[:600])
    prompt = (
        "Você é um analista que prepara um briefing de notícias de IA e tecnologia para um estudante de IA. "
        "Com base na lista abaixo, escreva em português do Brasil, em Markdown: \n"
        "1) '## Destaques' com os 5 a 8 assuntos mais importantes (cite o número do item entre colchetes);\n"
        "2) '## Por categoria' com um parágrafo curto por categoria presente;\n"
        "3) '## Tendências' com 2 a 4 observações.\n\n" + "\n".join(lines)
    )
    return _call_claude(api_key, model, prompt, max_tokens=2000)


def simple_digest(items: list[dict]) -> str:
    """Briefing sem IA: agrupa por categoria com os principais títulos."""
    by_cat: dict[str, list[dict]] = {}
    for it in items:
        by_cat.setdefault(it.get("category") or "Sem categoria", []).append(it)
    parts = [f"**{len(items)} itens** de {len({i.get('source_name') for i in items})} fontes.\n"]
    for cat, its in sorted(by_cat.items(), key=lambda kv: -len(kv[1])):
        parts.append(f"## {cat} ({len(its)})")
        for it in its[:6]:
            parts.append(f"- {it.get('title')} — _{it.get('source_name')}_")
        if len(its) > 6:
            parts.append(f"- … e mais {len(its) - 6}")
        parts.append("")
    return "\n".join(parts)
